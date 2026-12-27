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


def test_freio_de_teto_corta_mesmo_quem_ja_foi_freado_2_vezes_e_segura_so_os_grandes(monkeypatch):
    q, t = _fila_parada(model="phi4:14b")
    swap = {"v": 7.6}
    monkeypatch.setattr(ai_queue.macmem, "estado", lambda max_age_s=0: {"nivel": 1, "nome": "x", "livre_gb": 9.0, "swap_gb": swap["v"], "wired_gb": 2.0, "total_gb": 16.0})
    monkeypatch.setattr(q, "installed_models", lambda: [{"name": "phi4:14b", "size_gb": 8.4}, {"name": "coder:14b", "size_gb": 8.4}, {"name": "qwen2.5:7b", "size_gb": 4.4}])
    monkeypatch.setattr(q, "_after", lambda *a: None)
    q._active, t.meta["freios"] = t, q.FREIO_MAX
    assert q.frear() is None and q.frear(teto=True) == t.task_id
    q._devolver(t, "phi4:14b")
    pequena = q.submit(registry.get("inv"), kind="generate", model="qwen2.5:7b", payload={"prompt": "p"})
    outro_grande = q.submit(registry.get("inv"), kind="generate", model="coder:14b", payload={"prompt": "g"})
    with q._cond:
        assert q._escolher_proxima_no_lock() is pequena      # os pequenos seguem trabalhando
        assert q._escolher_proxima_no_lock() is None         # nenhum grande entra com o swap alto
        swap["v"] = 5.0
        assert q._escolher_proxima_no_lock() is t            # baixou: volta na ordem de antes
        swap["v"] = 7.6
        assert q._escolher_proxima_no_lock() is None
        q._grandes_esperam_ate = time.time() - 1             # 10 min: não fica parado para sempre
        assert q._escolher_proxima_no_lock() is outro_grande


def _mem(livre, swap, nivel=1):
    return {"nivel": nivel, "nome": "x", "livre_gb": livre, "swap_gb": swap, "wired_gb": 2.0, "total_gb": 16.0}


def test_freio_encerra_o_modelo_que_nao_responde_e_a_tarefa_volta(monkeypatch):
    """22/12/2026 18:21: o freio levou 153 s porque o modelo ainda lia o texto e não soltava palavra."""
    comecou, morreu, pedidos = threading.Event(), threading.Event(), []

    def fake(req):
        body = json.loads(req.content or b"{}")
        if req.url.path == "/api/generate" and "prompt" in body:
            pedidos.append(1)
            if len(pedidos) == 1:
                comecou.set()
                assert morreu.wait(10)
                return httpx.Response(500, json={"error": "model runner has unexpectedly stopped"})
        return FakeOllama()(req)

    monkeypatch.setattr(ai_queue.AIQueue, "FREIO_RESPIRO_S", 0.0)
    monkeypatch.setattr(ai_queue.AIQueue, "FREIO_PRAZO_S", 0.1)
    monkeypatch.setattr(ai_queue.macmem, "encerrar_modelos", lambda: morreu.set() or 1)
    q = make_queue(fake)
    registry.register(manifest("fal", ai={"providers": ["ollama"], "models": ["*"], "priority": 0}))
    t = q.submit(registry.get("fal"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    assert comecou.wait(5)
    assert q.frear() == t.task_id
    assert q.wait(t, 10)["response"].startswith("eco:")
    assert t.status == "completed" and len(pedidos) == 2


def test_freio_atendido_a_tempo_nao_encerra_nada(monkeypatch):
    mortes = []
    monkeypatch.setattr(ai_queue.AIQueue, "FREIO_PRAZO_S", 0.0)
    monkeypatch.setattr(ai_queue.macmem, "encerrar_modelos", lambda: mortes.append(1) or 1)
    q, t = _fila_parada()
    t.meta["freio_pedido"] = True
    q._garantir_freio(t)                     # já saiu da vez
    q._active = t
    t.meta.pop("freio_pedido")
    q._garantir_freio(t)                     # já foi atendido
    assert mortes == []


def test_encerra_so_o_modelo_filho_do_ollama(monkeypatch):
    import types
    ps = ("  10     1 /Applications/Ollama.app/Contents/Resources/ollama serve\n"
          "  11    10 /Applications/Ollama.app/Contents/Resources/llama-server --model x\n"
          "  12     1 /opt/homebrew/bin/llama-server --model y\n"
          "  13    10 /bin/sh -c outra coisa\n")
    mortos = []
    monkeypatch.setattr(ai_queue.macmem.subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=ps))
    monkeypatch.setattr(ai_queue.macmem.os, "kill", lambda pid, s: mortos.append(pid))
    assert ai_queue.macmem.encerrar_modelos() == 0 and mortos == []      # nos testes a trava segura
    monkeypatch.setattr(ai_queue.macmem, "ativo", lambda: True)
    assert ai_queue.macmem.encerrar_modelos() == 1 and mortos == [11]


def test_grande_espera_na_porta_e_o_pequeno_passa(monkeypatch):
    q, t = _fila_parada(model="phi4:14b")
    agora = {"m": _mem(6.65, 5.09)}
    monkeypatch.setattr(ai_queue.macmem, "estado", lambda max_age_s=0: agora["m"])
    t.status, t.blocked_reason, t.mem_wait_start = "queued", "waiting_memory", time.time()
    t.meta["precisa_gb"] = 10.6
    q._heap.append(t)
    pequena = q.submit(registry.get("inv"), kind="generate", model="qwen2.5:7b", payload={"prompt": "p"})
    with q._cond:
        assert q._escolher_proxima_no_lock() is pequena
        assert q._escolher_proxima_no_lock() is None
        t.mem_wait_start = time.time() - q.PORTA_ESPERA_S - 1     # esperou 10 min: aceita um pouco mais
        assert q._escolher_proxima_no_lock() is t


def test_nem_esperando_o_grande_entra_para_bater_no_teto():
    q, _ = _fila_parada()
    assert q._cabe_apertado(_mem(7.19, 6.14), 10.6, esperou_s=9999) is False


def test_tarefa_freada_volta_com_a_espera_zerada(monkeypatch):
    q, t = _fila_parada(model="phi4:14b")
    monkeypatch.setattr(q, "_after", lambda *a: None)
    q._active, t.mem_wait_start, t.meta["freio_pedido"] = t, time.time() - 1700, True
    q._devolver(t, "phi4:14b")
    assert t.mem_wait_start is None          # senão expirava 100 s depois


def test_grande_com_subida_prevista_de_swap_alta_espera_na_porta():
    """26/12: 14b (11.3 GB) entrava com 5.7 GB livres e swap 0.08 -> swap subia >2 GB e tomava freio 20x."""
    q, _ = _fila_parada()
    assert q._cabe_apertado(_mem(5.7, 0.08), 11.3) is False
    assert q._cabe_apertado(_mem(5.7, 0.08), 11.3, esperou_s=9999) is False
    assert q._cabe_apertado(_mem(7.5, 0.08), 11.3) is True


def test_grande_freado_duas_vezes_segura_modelos_grandes(monkeypatch):
    q, t = _fila_parada(model="qwen2.5-coder:14b")
    monkeypatch.setattr(q, "installed_models", lambda: [{"name": "qwen2.5-coder:14b", "size_gb": 9.0}])
    monkeypatch.setattr(q, "_after", lambda *a: None)
    q._active = t
    t.meta["freios"] = q.FREIO_MAX
    t.meta["freio_pedido"] = True
    q._devolver(t, "qwen2.5-coder:14b")
    assert "qwen2.5-coder:14b" in q._grandes and q._grandes_esperam_ate > time.time()
