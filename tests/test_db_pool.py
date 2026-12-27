"""Testes de reconexão do pool PostgreSQL em `gateway/db.py`."""
from __future__ import annotations

import pytest

psycopg2 = pytest.importorskip("psycopg2")

from gateway import db  # noqa: E402


class _FakeCursor:
    def __init__(self, conn: "_FakeConn"):
        self._conn = conn
        self.description = [("ok",)]
        self.rowcount = 1

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params):
        if self._conn.erro is not None:
            raise self._conn.erro
        self._conn.executados.append((sql, params))

    def fetchone(self):
        return {"ok": 1}

    def fetchall(self):
        return [{"ok": 1}]


class _FakeConn:
    def __init__(self, erro: Exception | None = None):
        self.erro = erro
        self.autocommit = False
        self.fechada = False
        self.executados: list[tuple[str, tuple]] = []

    def cursor(self):
        return _FakeCursor(self)


class _FakePool:
    """Simula `ThreadedConnectionPool` com `minconn` conexões ociosas pré-abertas."""

    def __init__(self, ociosas: list[_FakeConn], novas: list[_FakeConn], *, minconn: int = 2):
        self.minconn = minconn
        self._ociosas = list(ociosas)
        self._novas = list(novas)
        self.devolvidas: list[tuple[_FakeConn, bool]] = []

    def getconn(self) -> _FakeConn:
        if self._ociosas:
            return self._ociosas.pop()
        return self._novas.pop(0)

    def putconn(self, conn: _FakeConn, close: bool = False) -> None:
        self.devolvidas.append((conn, close))
        if close:
            conn.fechada = True
        elif len(self._ociosas) < self.minconn:
            self._ociosas.append(conn)


def test_pg_run_drena_todas_conexoes_ociosas_mortas_antes_de_falhar(monkeypatch):
    """Com minconn=2 conexões ociosas mortas (ex.: PG reiniciou ou derrubou sessões ociosas),
    `_pg_run` precisa descartar as duas e abrir uma nova na 3ª tentativa em vez de falhar na 2ª."""
    err = psycopg2.OperationalError(
        "server closed the connection unexpectedly\n"
        "\tThis probably means the server terminated abnormally\n"
        "\tbefore or while processing the request.\n"
    )
    morta1, morta2 = _FakeConn(erro=err), _FakeConn(erro=err)
    viva = _FakeConn()
    pool = _FakePool([morta1, morta2], [viva], minconn=2)
    monkeypatch.setattr(db, "_pg_pool", lambda: pool)

    res = db._pg_run("SELECT 1 AS ok", (), "uma")

    assert res == {"ok": 1}
    assert morta1.fechada and morta2.fechada
    assert not viva.fechada
    assert len(viva.executados) == 1
    assert [close for _, close in pool.devolvidas] == [True, True, False]


def test_pg_run_repassa_erro_se_conexao_nova_tambem_falhar(monkeypatch):
    """Se todas as ociosas e também a conexão nova falharem, propaga o erro sem laço infinito."""
    err = psycopg2.InterfaceError("connection already closed")
    morta1, morta2, morta3 = _FakeConn(erro=err), _FakeConn(erro=err), _FakeConn(erro=err)
    pool = _FakePool([morta1, morta2], [morta3], minconn=2)
    monkeypatch.setattr(db, "_pg_pool", lambda: pool)

    with pytest.raises(psycopg2.InterfaceError):
        db._pg_run("SELECT 1", (), "nada")

    assert morta1.fechada and morta2.fechada and morta3.fechada
    assert [close for _, close in pool.devolvidas] == [True, True, True]
