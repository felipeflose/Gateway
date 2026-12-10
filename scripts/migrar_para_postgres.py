"""Copia o banco SQLite antigo do Gateway (data/gateway.db) para o PostgreSQL (gateway_db). Migração de 29/11/2026.

Uso (com o Gateway PARADO, para nada ser escrito no meio):
    .venv/bin/python scripts/migrar_para_postgres.py postgresql://felipeflose@localhost:5432/gateway_db

- Cria as tabelas no PostgreSQL (mesmo esquema de gateway/db.py) e copia tudo, tabela por tabela.
- Recusa se o PostgreSQL já tiver dados (não sobrescreve nada); use --substituir só se tiver certeza.
- No fim confere a contagem de linhas de cada tabela e acerta as sequências (audit_events, ai_usage).
- Não apaga nem altera o SQLite: ele fica como cópia de segurança.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import psycopg2  # noqa: E402
import psycopg2.extras  # noqa: E402

from gateway import config, db  # noqa: E402

TABELAS = list(db.PKS) + ["audit_events", "ai_usage"]


def main(url: str, substituir: bool = False) -> int:
    src = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)
    src.row_factory = sqlite3.Row
    dst = psycopg2.connect(url)
    dst.autocommit = False
    cur = dst.cursor()
    for ddl in db._pg_schema():
        cur.execute(ddl)
    cheias = []
    for t in TABELAS:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        if cur.fetchone()[0]:
            cheias.append(t)
    if cheias and not substituir:
        print(f"PostgreSQL já tem dados em {cheias}; nada foi copiado (use --substituir).")
        return 2
    if cheias:
        cur.execute("TRUNCATE " + ", ".join(TABELAS) + " RESTART IDENTITY")
    resumo = []
    for t in TABELAS:
        cols = [r[1] for r in src.execute(f"PRAGMA table_info({t})")]
        if not cols:
            continue
        rows = src.execute(f"SELECT {', '.join(cols)} FROM {t}").fetchall()
        if rows:
            psycopg2.extras.execute_values(cur, f"INSERT INTO {t} ({', '.join(cols)}) VALUES %s",
                                           [tuple(r) for r in rows], page_size=2000)
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        n_dst = cur.fetchone()[0]
        resumo.append((t, len(rows), n_dst))
        if n_dst != len(rows):
            dst.rollback()
            print(f"Contagem diferente em {t}: SQLite {len(rows)} x PostgreSQL {n_dst}. Desfeito.")
            return 1
    for t in ("audit_events", "ai_usage"):
        cur.execute(f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), COALESCE((SELECT MAX(id) FROM {t}), 0) + 1, false)")
    dst.commit()
    for t, a, b in resumo:
        print(f"{t:<20} {a:>8} → {b:>8}")
    print("ok")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(args[0], substituir="--substituir" in sys.argv))
