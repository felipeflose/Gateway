"""Pedido aprovado é prioridade máxima: vai ao -1, na frente de todos (Felipe, 22/12/2026)."""
import pytest

from gateway import db, zeus, zeus_pedido


def _placar(monkeypatch, **p):
    monkeypatch.setattr(zeus, "placar", lambda: p)


def _info(**k):
    return {"pontos": 30, "reclamacoes": 30, "erros": 0, "sobe": 1, "freado": False, "falhas": None, **k}


def _esperando(n):
    for i in range(n):
        db.garantir_modelo("m:1b")
        db.execute("INSERT INTO ai_tasks(task_id,app,category,title,model,kind,priority,status,created_at) "
                   "VALUES(?,?,?,?,?,?,?,?,?)", (f"t{i}", "gateway", "prometeu_arena", "x", "m:1b", "generate", 5, "queued", 1.0))


def _ajustar(prio=5):
    return zeus.ajustar("gateway", "prometeu_arena", "prometeu_arena", prio)


def test_sem_pedido_nada_muda(monkeypatch):
    _placar(monkeypatch)
    assert _ajustar() == (5, None)
    _placar(monkeypatch, prometeu=_info())
    assert _ajustar()[0] == 4


@pytest.mark.parametrize("placar", [{}, {"prometeu": _info()}, {"prometeu": _info(sobe=0, freado=True, falhas="5/6")}])
@pytest.mark.parametrize("prio", [5, 1, 0])
def test_quem_pede_passa_por_todos(monkeypatch, placar, prio):
    _placar(monkeypatch, **placar)
    zeus_pedido.pedir("prometeu", "faltam provas")
    _esperando(3)
    nova, d = _ajustar(prio)
    assert nova == -1
    assert d == {"agente": "prometeu", "antes": prio, "depois": -1, "motivo": "pediu prioridade: faltam provas"}


def test_pedido_de_um_nao_vale_para_outro(monkeypatch):
    _placar(monkeypatch)
    zeus_pedido.pedir("atlas", "card urgente")
    assert _ajustar() == (5, None)


def test_sem_pedido_os_freios_continuam(monkeypatch):
    _placar(monkeypatch, prometeu=_info())
    _esperando(2)
    nova, d = _ajustar()
    assert nova == 5 and "já tem 2 esperando" in d["motivo"]


def test_na_fila_de_verdade_sai_antes_do_zero(monkeypatch):
    from gateway import ai_queue
    _placar(monkeypatch)
    zeus_pedido.pedir("prometeu", "faltam provas")
    q = ai_queue.AIQueue(start_worker=False)      # o trabalhador ligado pegava a tarefa antes da conferência
    monkeypatch.setattr(q, "_ensure_worker", lambda: None)
    monkeypatch.setattr(q, "installed_models", lambda *a, **k: [])
    app = {"name": "admin", "admin": True, "manifest": {}}
    q.submit(app, kind="generate", model="m:1b", payload={"prompt": "x"}, category="videos", priority=0)
    t = q.submit(app, kind="generate", model="m:1b", payload={"prompt": "x"}, category="prometeu_arena",
                 caller="prometeu_arena", priority=5)
    assert t.priority == -1 and sorted(q._heap)[0] is t
    assert db.one("SELECT priority FROM ai_tasks WHERE task_id=?", (t.task_id,))["priority"] == -1
