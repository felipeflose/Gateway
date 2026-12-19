"""NVIDIA e a fila: por enquanto (19/12/2026) nenhum agente da fila usa a NVIDIA; só o Hércules e o Asclépio, fora dela."""
import json

import httpx
import pytest

from gateway import ai_queue, db, nvidia_api, registry
from tests.conftest import manifest, pais
from tests.test_ai_queue import FakeOllama, make_queue

ARMA = nvidia_api.ARMA


class FakeNuvem(FakeOllama):
    def __init__(self, resposta="{\"ok\": true}", status=200):
        super().__init__()
        self.nuvem, self.resposta, self.status = [], resposta, status

    def __call__(self, req: httpx.Request):
        if req.url.host == "integrate.api.nvidia.com":
            self.nuvem.append((req.headers.get("authorization"), json.loads(req.content)))
            if self.status != 200:
                return httpx.Response(self.status, text="rate limit")
            return httpx.Response(200, json={"choices": [{"message": {"content": self.resposta}, "finish_reason": "stop"}],
                                             "usage": {"prompt_tokens": 50, "completion_tokens": 7}})
        return super().__call__(req)


@pytest.fixture(autouse=True)
def chave(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-teste")


def _app(providers=("ollama", "nvidia")):
    m = manifest()
    m["ai"]["providers"] = list(providers)
    m["ai"]["models"] = ["qwen2.5:7b", ARMA]
    registry.register(m)
    return registry.get("demo")


def test_fila_nao_aceita_modelo_da_nvidia_nem_de_app_que_declarou():
    """Felipe, 19/12/2026: por enquanto, só o Hércules e o Asclépio usam a NVIDIA, e fora da fila."""
    fake = FakeNuvem()
    q = make_queue(fake, start=False)
    for prov in (("ollama", "nvidia"), ("ollama",)):
        with pytest.raises(ai_queue.QueueDenied, match="só o Hércules e o Asclépio"):
            q.submit(_app(providers=prov), kind="generate", model=ARMA, payload={"prompt": "x"})
    assert not fake.nuvem


def test_nunca_baixa_nem_apaga_arma_da_nuvem():
    q = make_queue(FakeNuvem(), start=False)
    assert q.pull(ARMA)[0] is True and q.delete_model(ARMA)[0] is False


def test_teto_do_dia_e_sem_chave(monkeypatch):
    import time
    pais(apps=("gateway",), modelos=(ARMA,))
    for i in range(3):
        db.execute("INSERT INTO ai_tasks(task_id, app, kind, model, status, created_at) VALUES(?,?,?,?,?,?)",
                   (f"n{i}", "gateway", "generate", ARMA, "completed", time.time()))
    monkeypatch.setattr(nvidia_api, "MAX_DIA", 3)
    assert nvidia_api.pode_usar() == (False, "teto do dia (3/3 chamadas)")
    monkeypatch.setattr(nvidia_api, "MAX_DIA", 10)
    assert nvidia_api.pode_usar()[0]
    monkeypatch.delenv("NVIDIA_API_KEY")
    assert nvidia_api.pode_usar() == (False, "sem NVIDIA_API_KEY no .env")


def _stats(modelo, ok, falhas):
    return {("cerbero", modelo): {"ok": ok, "falhas": falhas, "total": ok + falhas,
                                  "taxa_ok_pct": round(100 * ok / max(1, ok + falhas), 1), "dur_s": 1.0}}


def test_prometeu_nunca_entrega_a_nvidia_aos_agentes_da_fila():
    """Mesmo com todos os locais errando, o agente da fila fica com arma local (19/12/2026)."""
    from gateway import prometeu
    inst = ["qwen2.5-coder:3b", "qwen2.5-coder:14b"]
    ruins = {}
    for m in inst:
        ruins.update(_stats(m, 1, 9))
    for stats in ({}, ruins):
        assert not nvidia_api.eh_remoto(prometeu.arma_para_agente("cerbero", instalados=inst, stats_ag=stats)["modelo"])
