"""O mundo vivo da arena: onde está cada modelo, tirado do banco (Felipe, 30/12/2026)."""
import json
import time

from gateway import arena_prometeu, atlas, db


def _tarefa(tid, modelo, categoria, status, titulo="", quando=None):
    db.garantir_modelo(modelo)
    db.execute("INSERT INTO ai_tasks(task_id,app,category,title,model,kind,priority,status,created_at,started_at) "
               "VALUES(?,?,?,?,?,?,?,?,?,?)", (tid, "admin", categoria, titulo, modelo, "generate", 3, status,
                                                quando or time.time(), quando or time.time()))


def test_cada_heroi_esta_onde_o_banco_diz(monkeypatch):
    monkeypatch.setattr(atlas, "_modelos_instalados_fila",
                        lambda: ["parado:7b", "lutando:7b", "servindo:7b", "nomic-embed-text:latest"])
    _tarefa("a", "lutando:7b", "prometeu_arena", "completed", "arena juiz_kpi: lutando:7b")
    _tarefa("b", "lutando:7b", "prometeu_arena", "running", "arena juiz_kpi: lutando:7b")
    _tarefa("c", "servindo:7b", "investigador", "running")
    _tarefa("d", "esperando:7b", "general", "queued")
    db.execute("INSERT INTO audit_events(ts,module,action,target,status) VALUES(?,?,?,?,'ok')",
               (time.time(), "ai", "model_deleted", "morto:3b"))
    m = arena_prometeu.mundo()
    lugar = {h["modelo"]: h["lugar"] for h in m["herois"]}
    assert lugar == {"parado:7b": "acampamento", "lutando:7b": "arena", "servindo:7b": "campanha",
                     "esperando:7b": "portao", "morto:3b": "hades"}
    assert m["luta"] == {"modelo": "lutando:7b", "funcao": "juiz_kpi", "golpes": 1, "total": 6}
    assert [h["na_fila"] for h in m["herois"] if h["modelo"] == "esperando:7b"] == [1]
    quem = {h["modelo"]: h["empunha"] for h in m["herois"]}
    assert quem["servindo:7b"] == "investigador" and quem["esperando:7b"] == "gateway" and quem["parado:7b"] == ""
    assert all(h["arma"]["nome"] for h in m["herois"])
