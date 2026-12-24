"""Consulta de métrica quebrada vira 0 e ninguém vê (tabela inexistente fez "zero reclamações" passar por semanas)."""
from gateway import db, iris, iris_metricas


def test_consultas_da_iris_rodam(monkeypatch):
    iris._tabela()

    def estrita(sql, params=(), default=0):
        r = db.one(sql, params)
        return next(iter(r.values())) if r else default

    monkeypatch.setattr(iris_metricas, "_q1", estrita)
    assert iris_metricas.calcular_maturidade_iris(forcar=True)
