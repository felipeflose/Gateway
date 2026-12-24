"""Consulta de métrica quebrada vira 0 e ninguém vê (tabela inexistente fez "zero reclamações" passar por semanas)."""
from gateway import db, iris, iris_metricas


def test_consultas_da_iris_rodam(monkeypatch):
    iris._tabela()

    def estrita(sql, params=(), default=0):
        r = db.one(sql, params)
        return next(iter(r.values())) if r else default

    monkeypatch.setattr(iris_metricas, "_q1", estrita)
    assert iris_metricas.calcular_maturidade_iris(forcar=True)


def test_data_do_jira_vira_segundos():
    assert iris_metricas._epoca_jira("2026-12-22T09:59:08.332-0300") == 1797944348.332
    assert iris_metricas._epoca_jira(None) == 0.0


def test_like_sem_parametro_conta_no_postgres():
    """`%` de um LIKE com parâmetros vazios estourava no psycopg2 e a contagem virava 0."""
    import os

    import pytest
    url = os.environ.get("GATEWAY_TEST_PG_URL")
    psycopg2 = pytest.importorskip("psycopg2")
    if not url:
        pytest.skip("sem PostgreSQL de teste")
    from gateway.maturidade import base
    pg = base.PgAppReader.__new__(base.PgAppReader)
    pg._conn, pg._tables = psycopg2.connect(url), {"pg_class"}
    try:
        assert pg.count("pg_class", "relname LIKE '%class%'") >= 1
    finally:
        pg._conn.close()
