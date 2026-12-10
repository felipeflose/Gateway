"""Trilha de auditoria única. Só metadados: nunca texto, legenda, mídia, prompt, token ou segredo."""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Optional

from . import config, db

log = logging.getLogger("gateway")

_FIELDS = ("module", "direction", "app", "action", "target", "ref", "kind", "bytes", "status", "error", "latency_ms")


def record(module: str, action: str, *, app: Optional[str] = None, direction: Optional[str] = None,
           target: Optional[str] = None, ref: Optional[str] = None, kind: Optional[str] = None,
           bytes: Optional[int] = None, status: str = "ok", error: Optional[str] = None,
           latency_ms: Optional[int] = None) -> None:
    if error:
        error = str(error)[:300]
    row = dict(module=module, direction=direction, app=app, action=action, target=target, ref=ref, kind=kind,
               bytes=bytes, status=status, error=error, latency_ms=latency_ms)
    sql = f"INSERT INTO audit_events(ts,{','.join(_FIELDS)}) VALUES(?,{','.join('?' * len(_FIELDS))})"
    try:
        db.execute(sql, (time.time(), *[row[f] for f in _FIELDS]))
    except Exception as e:  # noqa: BLE001
        # audit_events.app aponta para apps (FK): nome que não é app (pedido com nome errado, app de outro Mac)
        # não pode fazer a auditoria se perder; grava sem a ligação e guarda o nome no erro.
        if not app or "foreign key" not in str(e).lower():
            raise
        row = {**row, "app": None, "error": (f"app desconhecida: {app}; " + (error or ""))[:300]}
        db.execute(sql, (time.time(), *[row[f] for f in _FIELDS]))
    log.info(json.dumps({"audit": row}, ensure_ascii=False))


def list_events(app: Optional[str] = None, module: Optional[str] = None, target: Optional[str] = None,
                since: Optional[float] = None, limit: int = 100) -> list[dict]:
    where, params = [], []
    for col, val in (("app", app), ("module", module), ("target", target)):
        if val:
            where.append(f"{col}=?")
            params.append(val)
    if since:
        where.append("ts>=?")
        params.append(since)
    sql = "SELECT * FROM audit_events"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(max(1, min(int(limit), 2000)))
    return db.query(sql, params)


def purge_old() -> int:
    """Retenção: auditoria antiga, ids vistos/enviados, cache de mídia, idempotência e corpos de webhook."""
    t = time.time()
    cur = db.execute("DELETE FROM audit_events WHERE ts<?", (t - config.AUDIT_RETENTION_DAYS * 86400,))
    db.execute("DELETE FROM wa_seen_ids WHERE ts<?", (t - 7 * 86400,))
    db.execute("DELETE FROM wa_sent_ids WHERE ts<?", (t - 7 * 86400,))
    db.execute("DELETE FROM wa_media_cache WHERE ts<?", (t - 86400,))
    db.execute("DELETE FROM idempotency WHERE ts<?", (t - 86400,))
    db.execute("UPDATE webhook_queue SET body=NULL WHERE status IN ('dead','dropped') AND updated_at<?",
               (t - 7 * 86400,))
    db.execute("DELETE FROM webhook_queue WHERE status='delivered' AND updated_at<?", (t - 30 * 86400,))
    return cur.rowcount


def idem_get(app: str, client_ref: Optional[str]) -> Any:
    if not client_ref:
        return None
    r = db.one("SELECT result, ts FROM idempotency WHERE app=? AND client_ref=?", (app, client_ref))
    if r and time.time() - r["ts"] < 86400:
        return json.loads(r["result"])
    return None


def idem_put(app: str, client_ref: Optional[str], result: Any) -> None:
    if not client_ref:
        return
    db.execute("INSERT OR REPLACE INTO idempotency(app,client_ref,result,ts) VALUES(?,?,?,?)",
               (app, client_ref, json.dumps(result, ensure_ascii=False, default=str), time.time()))
