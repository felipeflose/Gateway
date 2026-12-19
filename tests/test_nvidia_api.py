"""NVIDIA na fila: pista expressa só para o Hércules, o Asclépio e a prova do Prometeu (19/12/2026); nenhum agente da fila."""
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
        if req.url.host == httpx.URL(nvidia_api.URL).host:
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


def test_fila_so_aceita_nvidia_do_hercules_do_asclepio_e_da_prova_do_prometeu():
    """Felipe, 19/12/2026: por enquanto, só o Hércules e o Asclépio usam a NVIDIA (o Prometeu prova)."""
    fake = FakeNuvem()
    q = make_queue(fake, start=False)
    for quem in (None, "cerbero", "atlas", "falador"):
        with pytest.raises(ai_queue.QueueDenied, match="só o Hércules e o Asclépio"):
            q.submit(_app(), kind="generate", model=ARMA, payload={"prompt": "x"}, caller=quem)
    assert not fake.nuvem
    for quem in ("hercules", "asclepio", "prometeu"):
        t = q.submit(_app(), kind="chat", model=ARMA, payload={"messages": [{"role": "user", "content": "oi"}]}, caller=quem)
        assert q.wait(t, 10)["message"]["content"] == '{"ok": true}'
    assert len(fake.nuvem) == 3


def test_pista_expressa_passa_na_frente_e_direto():
    """Com um modelo local ocupando a fila (e outros esperando), a NVIDIA roda já, com prioridade 0 e lastro."""
    fake = FakeNuvem()
    q = make_queue(fake, start=False)                 # o worker local parado = a fila local "ocupada"
    app = _app()
    local = q.submit(app, kind="generate", model="qwen2.5:7b", payload={"prompt": "demora"}, priority=0)
    t = q.submit(app, kind="chat", model=ARMA, payload={"messages": [{"role": "user", "content": "já"}]}, caller="hercules")
    assert q.wait(t, 10)["message"]["content"] == '{"ok": true}'
    assert local.status == "queued", "a local continua esperando a vez dela"
    r = db.one("SELECT status, priority, category, model FROM ai_tasks WHERE task_id=?", (t.task_id,))
    assert r == {"status": "completed", "priority": 0, "category": "hercules", "model": ARMA}
    assert db.one("SELECT COUNT(*) n FROM audit_events WHERE ref=? AND action IN ('queued','executed')", (t.task_id,))["n"] == 2
    assert not any(p in ("/api/pull", "/api/generate", "/api/chat") for p, _ in fake.calls), "não toca no Ollama"


def test_falha_da_pista_expressa_vai_ao_tartaro():
    fake = FakeNuvem(status=429)
    q = make_queue(fake, start=False)
    t = q.submit(_app(), kind="generate", model=ARMA, payload={"prompt": "x"}, caller="asclepio")
    with pytest.raises(Exception, match="429"):
        q.wait(t, 10)
    assert t.status == "failed"
    e = db.one("SELECT origem, agente, task_id FROM tartaro_erros WHERE modelo=?", (ARMA,))
    assert e == {"origem": "ai_queue", "agente": "asclepio", "task_id": t.task_id}


def test_reinicio_nao_retoma_tarefa_expressa():
    pais(apps=("demo",), modelos=(ARMA,))
    _app()
    import time
    db.execute("INSERT INTO ai_tasks(task_id, app, category, model, kind, priority, status, created_at) "
               "VALUES('e1','demo','hercules',?,'chat',0,'running',?)", (ARMA, time.time()))
    make_queue(FakeNuvem(), start=False)
    assert db.one("SELECT status FROM ai_tasks WHERE task_id='e1'")["status"] == "cancelled"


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


def test_cerbero_nao_cancela_tarefa_da_pista_expressa(monkeypatch):
    """19/12/2026: o Cérbero cancelou duas provas do Kimi como 'órfãs' porque elas não estão no heap."""
    import threading
    import time
    from gateway import cerbero
    solta = threading.Event()
    q = make_queue(FakeNuvem(), start=False)
    monkeypatch.setattr(q, "_execute", lambda t, m: solta.wait(10) and {"message": {"content": "ok"}})
    t = q.submit(_app(), kind="chat", model=ARMA, payload={"messages": [{"role": "user", "content": "x"}]}, caller="hercules")
    for _ in range(100):
        if db.one("SELECT status FROM ai_tasks WHERE task_id=?", (t.task_id,))["status"] == "running":
            break
        time.sleep(0.05)
    db.execute("UPDATE ai_tasks SET created_at=? WHERE task_id=?", (time.time() - 600, t.task_id))
    monkeypatch.setattr(cerbero.ai_queue, "get_queue", lambda: q)
    cerbero.limpar_zumbis_fila()
    assert db.one("SELECT status FROM ai_tasks WHERE task_id=?", (t.task_id,))["status"] == "running"
    solta.set()
    q.wait(t, 10)


def test_prazo_de_verdade_mesmo_se_a_nvidia_prende_a_conexao():
    """19/12/2026: chamadas presas por 10 a 20 min com timeout de 5. O prazo vale para a chamada inteira."""
    import time as _t
    class Presa:
        def post(self, *a, **k):
            _t.sleep(3)
    t0 = _t.time()
    with pytest.raises(nvidia_api.NvidiaApiErro, match="prazo"):
        nvidia_api.executar("chat", ARMA, {"messages": [{"role": "user", "content": "x"}], "options": {"timeout_s": 0.5}},
                            http=Presa())
    assert _t.time() - t0 < 2
