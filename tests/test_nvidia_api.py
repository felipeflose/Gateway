"""Arma da nuvem: a NVIDIA passa pela fila como as outras armas, sem tocar no Ollama nem na memória do Mac."""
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


def test_arma_da_nuvem_passa_pela_fila_sem_tocar_no_ollama():
    fake = FakeNuvem()
    q = make_queue(fake)
    t = q.submit(_app(), kind="generate", model=ARMA,
                 payload={"prompt": "classifique", "system": "triador", "format": "json", "options": {"num_predict": 300, "temperature": 0.1}})
    res = q.wait(t, 10)
    assert res["response"] == '{"ok": true}' and t.status == "completed" and t.meta["eval_count"] == 7
    auth, body = fake.nuvem[0]
    assert auth == "Bearer nvapi-teste" and body["model"] == "moonshotai/kimi-k3.1-pro"
    assert body["messages"][0]["content"].startswith("Responda SÓ com JSON") and body["messages"][-1]["content"] == "classifique"
    assert not any(p in ("/api/pull", "/api/generate", "/api/chat", "/api/delete") for p, _ in fake.calls), "não toca no Ollama"
    assert db.one("SELECT status, model FROM ai_tasks WHERE task_id=?", (t.task_id,))["model"] == ARMA
    assert t.meta["lifecycle_action"].startswith("nuvem")


def test_chat_e_erro_da_nuvem_vao_para_o_registro():
    fake = FakeNuvem()
    q = make_queue(fake)
    app = _app()
    t = q.submit(app, kind="chat", model=ARMA, payload={"messages": [{"role": "user", "content": "oi"}]})
    assert q.wait(t, 10)["message"]["content"] == '{"ok": true}'
    fake.status = 429
    t = q.submit(app, kind="generate", model=ARMA, payload={"prompt": "x"})
    with pytest.raises(Exception, match="429"):
        q.wait(t, 10)
    assert t.status == "failed"


def test_app_sem_provedor_nvidia_e_barrada():
    q = make_queue(FakeNuvem(), start=False)
    with pytest.raises(ai_queue.QueueDenied, match="nvidia"):
        q.submit(_app(providers=("ollama",)), kind="generate", model=ARMA, payload={"prompt": "x"})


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


def test_prometeu_so_entrega_o_fogo_do_olimpo_a_quem_os_locais_deixam_na_mao():
    """Felipe, 18/12/2026: a NVIDIA é arma do Prometeu, pela fila, só para quem os modelos locais estão errando."""
    from gateway import prometeu
    inst = ["qwen2.5-coder:3b", "qwen2.5-coder:14b"]
    local = prometeu.arma_para_agente("cerbero", instalados=inst, stats_ag={})["modelo"]
    assert not nvidia_api.eh_remoto(local), "local indo bem: fica no local"
    f = prometeu.arma_para_agente("cerbero", instalados=inst, stats_ag=_stats(local, 2, 8))
    if nvidia_api.eh_remoto(f["modelo"]):
        assert f["modelo"] == ARMA and "Fogo do Olimpo" in f["motivo"] and f["arma"]["nome"] == "Fogo Roubado do Olimpo"
    else:                                       # o perfil pode ter outro local saudável: então ele vai para esse
        assert f["modelo"] != local
    # todos os locais do perfil ruins: o Fogo do Olimpo
    ruins = {}
    for m in inst:
        ruins.update(_stats(m, 1, 9))
    f = prometeu.arma_para_agente("cerbero", instalados=inst, stats_ag=ruins)
    assert f["modelo"] == ARMA, f["motivo"]
    # a nuvem também erra neste agente: não adianta, volta ao local
    ruins.update(_stats(ARMA, 1, 5))
    assert prometeu.arma_para_agente("cerbero", instalados=inst, stats_ag=ruins)["modelo"] != ARMA


def test_sem_chave_ou_no_teto_o_prometeu_nao_entrega_a_nuvem(monkeypatch):
    from gateway import prometeu
    inst = ["qwen2.5-coder:3b", "qwen2.5-coder:14b"]
    ruins = {}
    for m in inst:
        ruins.update(_stats(m, 1, 9))
    monkeypatch.setattr(nvidia_api, "MAX_DIA", 0)
    assert prometeu.arma_para_agente("cerbero", instalados=inst, stats_ag=ruins)["modelo"] != ARMA
    monkeypatch.setattr(nvidia_api, "MAX_DIA", 300)
    monkeypatch.delenv("NVIDIA_API_KEY")
    assert prometeu.arma_para_agente("cerbero", instalados=inst, stats_ag=ruins)["modelo"] != ARMA


def test_override_manual_vale_mais_que_a_nuvem():
    from gateway import prometeu
    inst = ["qwen2.5-coder:3b", "qwen2.5-coder:14b"]
    prometeu.definir_arma_agente("cerbero", "qwen2.5-coder:3b")
    ruins = _stats("qwen2.5-coder:3b", 0, 10)
    assert prometeu.arma_para_agente("cerbero", instalados=inst, stats_ag=ruins)["modelo"] == "qwen2.5-coder:3b"
