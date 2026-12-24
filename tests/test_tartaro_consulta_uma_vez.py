"""Uma coleta do Tártaro não repete consulta; fora dela nada fica guardado."""
from gateway import db, tartaro_metricas as tm


def test_coleta_nao_repete_consulta(monkeypatch):
    pedidos = []
    um, todos = db.one, db.query

    def one(sql, params=()):
        pedidos.append((sql, tuple(params)))
        return um(sql, params)

    def query(sql, params=()):
        pedidos.append((sql, tuple(params)))
        return todos(sql, params)

    one.__name__, query.__name__ = "one", "query"
    monkeypatch.setattr(db, "one", one)
    monkeypatch.setattr(db, "query", query)
    marca = tm._MEMO.set({})
    try:
        for _ in range(3):
            tm._q1("SELECT COUNT(*) FROM tartaro_erros WHERE status != 'resolvido'")
    finally:
        tm._MEMO.reset(marca)
    assert len(pedidos) == 1
    tm._q1("SELECT COUNT(*) FROM tartaro_erros WHERE status != 'resolvido'")
    tm._q1("SELECT COUNT(*) FROM tartaro_erros WHERE status != 'resolvido'")
    assert len(pedidos) == 3
