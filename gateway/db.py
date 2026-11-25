"""SQLite do Gateway (WAL). Uma conexão por thread."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Iterable

from . import config

_local = threading.local()
_db_path: Path = config.DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS apps (
    name TEXT PRIMARY KEY,
    manifest TEXT NOT NULL,
    token_hash TEXT,
    status TEXT NOT NULL DEFAULT 'active',      -- active | blocked
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    catalog_synced INTEGER NOT NULL DEFAULT 0,
    catalog_error TEXT
);
CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    module TEXT NOT NULL,          -- core | ai | catalog | whatsapp | procs
    direction TEXT,                -- in | out | admin
    app TEXT,
    action TEXT NOT NULL,
    target TEXT,                   -- chat jid, modelo, fqn, label...
    ref TEXT,                      -- message_id, task_id...
    kind TEXT,                     -- tipo de mensagem / categoria
    bytes INTEGER,
    status TEXT,
    error TEXT,
    latency_ms INTEGER
);
CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_events(ts);
CREATE INDEX IF NOT EXISTS idx_audit_app ON audit_events(app, ts);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS idempotency (
    app TEXT NOT NULL, client_ref TEXT NOT NULL, result TEXT NOT NULL, ts REAL NOT NULL,
    PRIMARY KEY (app, client_ref)
);
CREATE TABLE IF NOT EXISTS wa_sent_ids (message_id TEXT PRIMARY KEY, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS wa_seen_ids (message_id TEXT PRIMARY KEY, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS wa_unrouted_daily (day TEXT, chat_jid TEXT, n INTEGER, PRIMARY KEY (day, chat_jid));
CREATE TABLE IF NOT EXISTS wa_default_target (app TEXT PRIMARY KEY, jid TEXT, name TEXT);
CREATE TABLE IF NOT EXISTS webhook_queue (
    event_id TEXT PRIMARY KEY,
    app TEXT NOT NULL,
    url TEXT NOT NULL,
    body TEXT,                     -- apagado após entrega
    message_id TEXT,
    chat_jid TEXT,
    status TEXT NOT NULL,          -- pending | delivered | dead | dropped
    attempts INTEGER NOT NULL DEFAULT 0,
    next_at REAL NOT NULL,
    last_error TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_wh_next ON webhook_queue(status, next_at);
CREATE TABLE IF NOT EXISTS wa_media_cache (
    message_id TEXT PRIMARY KEY, chat_jid TEXT NOT NULL, raw TEXT NOT NULL, ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_tasks (
    task_id TEXT PRIMARY KEY,
    app TEXT, category TEXT, title TEXT, model TEXT, kind TEXT,
    priority INTEGER, status TEXT, error TEXT,
    created_at REAL, started_at REAL, finished_at REAL, duration_s REAL,
    prompt_chars INTEGER, eval_count INTEGER, prompt_eval_count INTEGER
);
CREATE INDEX IF NOT EXISTS idx_ai_tasks_created ON ai_tasks(created_at);
CREATE TABLE IF NOT EXISTS ai_pins (app TEXT NOT NULL, model TEXT NOT NULL, reason TEXT, ts REAL NOT NULL,
    PRIMARY KEY (app, model));
CREATE TABLE IF NOT EXISTS ai_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, app TEXT NOT NULL, provider TEXT NOT NULL,
    model TEXT, permit_id TEXT, input_tokens INTEGER, output_tokens INTEGER, cost_usd REAL, status TEXT
);
CREATE TABLE IF NOT EXISTS model_cards (
    model TEXT PRIMARY KEY,
    card TEXT NOT NULL,            -- JSON com a ficha técnica (gateway/model_cards.py)
    aptidao TEXT NOT NULL,         -- liberado | barrado
    motivo TEXT,
    versao_bateria INTEGER NOT NULL,
    digest TEXT,                   -- digest do modelo no Ollama: mudou, refaz a ficha
    medido_em REAL NOT NULL
);
"""


def set_db_path(path: Path) -> None:
    """Usado nos testes."""
    global _db_path
    _db_path = path
    _local.__dict__.clear()


def conn() -> sqlite3.Connection:
    c = getattr(_local, "conn", None)
    if c is None or getattr(_local, "path", None) != _db_path:
        _db_path.parent.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(_db_path, timeout=30, isolation_level=None, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        c.executescript(SCHEMA)
        _local.conn = c
        _local.path = _db_path
    return c


def execute(sql: str, params: Iterable[Any] = ()) -> sqlite3.Cursor:
    return conn().execute(sql, tuple(params))


def query(sql: str, params: Iterable[Any] = ()) -> list[dict]:
    return [dict(r) for r in conn().execute(sql, tuple(params)).fetchall()]


def one(sql: str, params: Iterable[Any] = ()) -> dict | None:
    r = conn().execute(sql, tuple(params)).fetchone()
    return dict(r) if r else None


def kv_get(key: str, default: Any = None) -> Any:
    r = one("SELECT v FROM kv WHERE k=?", (key,))
    return json.loads(r["v"]) if r else default


def kv_set(key: str, value: Any) -> None:
    execute("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
            (key, json.dumps(value, ensure_ascii=False)))


def now() -> float:
    return time.time()
