"""Freio da fila (Quíron) e quem pode tomar a vez (travamento do Mac de 21/12/2026, 19:22)."""
import json
import threading
import time

import httpx

from gateway import ai_queue, registry
from tests.conftest import manifest
from tests.test_ai_queue import FakeOllama, make_queue


def _fila_parada(prio=4, model="qwen2.5:7b"):
    q = make_queue(FakeOllama(), start=False)
    registry.register(manifest("inv", ai={"providers": ["ollama"], "models": ["*"], "priority": prio}))
    registry.register(manifest("fal", ai={"providers": ["ollama"], "models": ["*"], "priority": 1}))
    t = q.submit(registry.get("inv"), kind="generate", model=model, payload={"prompt": "a"})
    q._heap.remove(t)
    t.started_at = time.time() - 600
    return q, t


def test_agente_interno_nao_toma_a_vez_mas_video_toma():
    q, fundo = _fila_parada()
    urgente = q.submit(registry.get("fal"), kind="generate", model="qwen2.5:7b", payload={"prompt": "b"})
    for categoria in ("odisseu", "atlas"):
        urgente.category = categoria
        assert q._deve_ceder(fundo) is False
    urgente.category = "videos"
    assert q._deve_ceder(fundo) is True


def test_frear_sem_tarefa_rodando_nao_faz_nada():
    q, _ = _fila_parada()
    assert q.frear() is None


def test_frear_marca_a_tarefa_e_para_no_teto():
    q, t = _fila_parada(prio=0)
    q._active = t
    for n in range(1, q.FREIO_MAX + 1):
        assert q.frear() == t.task_id
        assert t.meta["freios"] == n
    assert t.meta["freio_pedido"] is True
    assert q.frear() is None                        # não fica sem andar


def test_frear_nao_mexe_na_transcricao_nem_na_nuvem():
    q, t = _fila_parada()
    q._active = t
    t.kind = "transcribe"
    assert q.frear() is None
    t.kind, t.model = "generate", "nvidia/x"
    assert q.frear() is None
    assert "freio_pedido" not in t.meta


def test_freio_corta_solta_o_modelo_e_a_tarefa_termina_depois(monkeypatch):
    comecou, ordem = threading.Event(), []

    def fake(req):
        body = json.loads(req.content or b"{}")
        if req.url.path == "/api/generate" and body.get("keep_alive") == 0:
            ordem.append("ejetou")
        elif req.url.path == "/api/generate" and "prompt" in body:
            ordem.append("gerou")
            if not comecou.is_set():
                def linhas():
                    for _ in range(300):
                        comecou.set()
                        time.sleep(0.02)
                        yield b'{"response":"x","done":false}\n'
                    yield b'{"response":"","done":true,"eval_count":1,"prompt_eval_count":1}\n'
                return httpx.Response(200, content=linhas())
        return FakeOllama()(req)

    monkeypatch.setattr(ai_queue.AIQueue, "FREIO_RESPIRO_S", 5.0)
    q = make_queue(fake)
    registry.register(manifest("fal", ai={"providers": ["ollama"], "models": ["*"], "priority": 0}))
    t = q.submit(registry.get("fal"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    assert comecou.wait(5)
    antes = time.time()
    assert q.frear() == t.task_id
    assert q.wait(t, 10)["response"].startswith("eco:")
    assert t.status == "completed" and t.meta["freios"] == 1 and "freio_pedido" not in t.meta
    assert ordem[:3] == ["gerou", "ejetou", "gerou"]
    assert q._respiro_ate >= antes + 5.0            # a memória tem tempo de voltar antes da próxima carga
