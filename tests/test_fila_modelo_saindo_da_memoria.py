"""Tártaro, timeout de agente_roteirista (22/12/2026): o phi4 foi descarregado com o pedido em andamento e a tarefa
falhou com "server is shutting down". A fila pede de novo uma vez; se repetir, falha de verdade."""
import json

import httpx
import pytest

from gateway import ai_queue, registry
from tests.conftest import manifest
from tests.test_ai_queue import FakeOllama, make_queue

ERRO = "llama-server completion error: server is shutting down"


def _rodar(monkeypatch, falhas, erro=ERRO):
    monkeypatch.setattr(ai_queue.AIQueue, "RECARGA_ESPERA_S", 0, raising=False)
    pedidos = []

    def fake(req):
        body = json.loads(req.content or b"{}")
        if req.url.path == "/api/generate" and "prompt" in body:
            pedidos.append(body)
            if len(pedidos) <= falhas:
                linhas = [{"response": "pela metade", "done": False}, {"error": erro}]
                return httpx.Response(200, content="\n".join(json.dumps(x) for x in linhas).encode())
        return FakeOllama()(req)

    q = make_queue(fake)
    registry.register(manifest("fal", ai={"providers": ["ollama"], "models": ["*"], "priority": 1}))
    t = q.submit(registry.get("fal"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    return q, t, pedidos


def test_modelo_saindo_da_memoria_pede_de_novo_e_termina(monkeypatch):
    q, t, pedidos = _rodar(monkeypatch, falhas=1)
    resposta = q.wait(t, 10)["response"]
    assert resposta.startswith("eco:") and "pela metade" not in resposta
    assert t.status == "completed" and len(pedidos) == 2


def test_se_repetir_falha_de_verdade(monkeypatch):
    q, t, pedidos = _rodar(monkeypatch, falhas=9)
    with pytest.raises(RuntimeError, match="shutting down"):
        q.wait(t, 10)
    assert t.status == "failed" and len(pedidos) == 2


def test_outro_erro_nao_e_repetido(monkeypatch):
    q, t, pedidos = _rodar(monkeypatch, falhas=9, erro="outro erro")
    with pytest.raises(RuntimeError, match="outro erro"):
        q.wait(t, 10)
    assert len(pedidos) == 1
