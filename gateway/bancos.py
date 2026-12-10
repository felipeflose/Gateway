"""Bancos das apps no PostgreSQL do Mac (pedido do Felipe, 29/11/2026: todo projeto guarda os dados lá).

Onde: PostgreSQL 16 (`brew services`, `localhost:5432`, usuário `felipeflose`, só conexões locais).
Um banco por app: `<app>_db` (hífen vira sublinhado), ou o nome em `database.name` no manifesto.
`"database": false` no manifesto = a app não guarda dados (o `gw check` aceita).

    scripts/gw db-create <app>   cria o banco (se não existir) e mostra a URL para o .env da app
"""
from __future__ import annotations

import os
import re
from typing import Optional

ADMIN_URL = os.environ.get("GATEWAY_PG_ADMIN_URL", "postgresql://felipeflose@localhost:5432/postgres")
HOST_URL = ADMIN_URL.rsplit("/", 1)[0]
NOME_OK = re.compile(r"[a-z][a-z0-9_]{1,62}")


def nome_do_banco(manifest: dict) -> Optional[str]:
    """Nome do banco da app, ou None se a app declarou que não guarda dados."""
    d = manifest.get("database")
    if d is False:
        return None
    if isinstance(d, dict) and d.get("name"):
        return str(d["name"])
    return f"{str(manifest.get('name', '')).replace('-', '_')}_db"


def url(nome: str) -> str:
    return f"{HOST_URL}/{nome}"


def _admin():
    import psycopg2
    c = psycopg2.connect(ADMIN_URL, connect_timeout=5)
    c.autocommit = True
    return c


def existe(nome: str) -> bool:
    c = _admin()
    try:
        with c.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (nome,))
            return cur.fetchone() is not None
    finally:
        c.close()           # `with conexão` no psycopg2 não fecha a conexão


def criar(nome: str) -> bool:
    """Cria o banco se não existir. True = criou agora; False = já existia."""
    if not NOME_OK.fullmatch(nome):
        raise ValueError(f"nome de banco inválido: {nome!r} (minúsculas, números e _, começando por letra)")
    if existe(nome):
        return False
    c = _admin()
    try:
        with c.cursor() as cur:
            cur.execute(f'CREATE DATABASE "{nome}"')       # nome já validado acima
    finally:
        c.close()
    return True


def tabelas(nome: str) -> int:
    import psycopg2
    c = psycopg2.connect(url(nome), connect_timeout=5)
    try:
        with c.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema NOT IN "
                        "('pg_catalog','information_schema')")
            return int(cur.fetchone()[0])
    finally:
        c.close()
