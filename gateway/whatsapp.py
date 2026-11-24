"""Módulo WhatsApp do núcleo: autorização de envios, roteamento do que chega, webhooks e grupo admin.

O sidecar Node (whatsapp/src/main.mjs) só mantém o socket. Toda decisão passa por aqui:
- antes de enviar, o sidecar chama `authorize()`; depois, `sent()`;
- cada mensagem nova vira `inbound()` → cópias na fila de webhooks das apps que recebem daquele chat.

Assinatura do webhook: HMAC-SHA256 do corpo com a chave `sha256(token_da_app)` em hex.
A app já tem o token; não existe segredo extra para guardar.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import threading
import time
import uuid
from typing import Any, Optional

import httpx

from . import audit, config, db, registry

log = logging.getLogger("gateway.whatsapp")

MEDIA_KEYS = ("imageMessage", "videoMessage", "documentMessage", "audioMessage", "stickerMessage")
WRAPPERS = ("ephemeralMessage", "viewOnceMessage", "viewOnceMessageV2", "viewOnceMessageV2Extension",
            "documentWithCaptionMessage", "editedMessage")
_http = httpx.Client(timeout=httpx.Timeout(900, connect=5))


# ---------- sidecar ----------

def sidecar(method: str, path: str, **kw) -> httpx.Response:
    headers = {"X-Internal-Token": config.INTERNAL_TOKEN}
    return _http.request(method, f"{config.WHATSAPP_SIDECAR_URL}{path}", headers=headers, **kw)


def sidecar_status() -> dict:
    try:
        r = sidecar("GET", "/internal/status", timeout=3)
        return r.json()
    except Exception as e:  # noqa: BLE001
        return {"connected": False, "status": "sidecar_offline", "last_error": str(e)[:200]}


# ---------- autorização ----------

def _self_ids(self_jid: Optional[str], self_lid: Optional[str]) -> set[str]:
    out = set()
    for j in (self_jid, self_lid):
        if j:
            out.add(j)
            user = j.split("@")[0].split(":")[0]
            dom = j.split("@")[1] if "@" in j else "s.whatsapp.net"
            out.add(f"{user}@{dom}")
    return out


def normalize_jid(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw or "@" in raw or raw == "self":
        return raw
    digits = "".join(c for c in raw if c.isdigit())
    return f"{digits}@s.whatsapp.net" if digits else raw


def default_target(app: str) -> Optional[dict]:
    return db.one("SELECT jid, name FROM wa_default_target WHERE app=?", (app,))


def set_default_target(app: str, jid: str, name: str) -> None:
    db.execute("INSERT OR REPLACE INTO wa_default_target(app,jid,name) VALUES(?,?,?)", (app, jid, name))
    audit.record("whatsapp", "default_target_set", app=app, target=jid, direction="admin")


def _allowed(list_: list[str], jid: str, self_ids: set[str]) -> bool:
    if "*" in list_:
        return True
    if jid in list_:
        return True
    return "self" in list_ and jid in self_ids


def _realpath_ok(path: str, roots: list[str]) -> bool:
    try:
        rp = os.path.realpath(path)
    except Exception:  # noqa: BLE001
        return False
    for r in roots:
        rr = os.path.realpath(r)
        if rp == rr or rp.startswith(rr.rstrip("/") + "/"):
            return True
    return False


def resolve_app(token: str) -> Optional[dict]:
    from .auth import is_admin_token
    if is_admin_token(token):
        return {"name": "admin", "admin": True, "status": "active", "manifest": {}}
    if token:
        return registry.app_for_token(token)
    if config.LEGACY_CLIENT:
        return registry.get(config.LEGACY_CLIENT)
    return None


def authorize(*, token: str, action: str, to: Optional[str], file_path: Optional[str],
              self_jid: Optional[str], self_lid: Optional[str], client_ref: Optional[str] = None,
              bytes_: Optional[int] = None) -> tuple[int, dict]:
    """Decide se um envio pode sair (pedido vindo do sidecar, com o token cru). Devolve (http_status, corpo)."""
    app = resolve_app(token)
    if not app:
        audit.record("whatsapp", "denied_token", direction="out", kind=action, status="denied")
        return 401, {"ok": False, "error": "token ausente ou inválido"}
    return authorize_app(app, action=action, to=to, file_path=file_path, self_jid=self_jid, self_lid=self_lid,
                         client_ref=client_ref)


def authorize_app(app: dict, *, action: str, to: Optional[str], file_path: Optional[str],
                  self_jid: Optional[str], self_lid: Optional[str], client_ref: Optional[str] = None) -> tuple[int, dict]:
    name = app["name"]
    if app.get("status") != "active":
        audit.record("whatsapp", "denied_blocked", app=name, direction="out", kind=action, status="denied")
        return 403, {"ok": False, "error": f"app '{name}' bloqueada no gateway"}
    prev = None
    if client_ref:
        from .audit import idem_get
        prev = idem_get(name, f"wa:{client_ref}")
        if prev:
            return 200, {"ok": True, "duplicate": True, "app": name, "previous": prev}
    wa = app["manifest"].get("whatsapp", {}) if not app.get("admin") else {"send_to": ["*"], "file_roots": ["/"],
                                                                            "rate_limit_per_min": 60}
    self_ids = _self_ids(self_jid, self_lid)
    target = normalize_jid(to or "")
    if not target:
        dt = default_target(name)
        target = (dt or {}).get("jid") or (wa.get("group") if not app.get("admin") else None) or "self"
    if target == "self":
        target = self_jid or ""
    if not target:
        return 400, {"ok": False, "error": "sem destino (e sessão sem self_jid)"}
    if not _allowed(wa.get("send_to", []), target, self_ids):
        audit.record("whatsapp", "denied_chat", app=name, direction="out", target=target, kind=action, status="denied")
        return 403, {"ok": False, "error": f"'{name}' não pode enviar para {target} (fora de whatsapp.send_to)"}
    if file_path is not None and not _realpath_ok(file_path, wa.get("file_roots", [])):
        audit.record("whatsapp", "denied_file", app=name, direction="out", target=target, kind=action, status="denied")
        return 403, {"ok": False, "error": "arquivo fora de whatsapp.file_roots da app"}
    if not registry.rate_ok(f"wa:{name}", int(wa.get("rate_limit_per_min", 20))):
        audit.record("whatsapp", "rate_limited", app=name, direction="out", target=target, kind=action, status="denied")
        return 429, {"ok": False, "error": "limite de envios por minuto da app"}
    if not registry.rate_ok("wa:global", config.WA_GLOBAL_SEND_PER_MIN):
        audit.record("whatsapp", "rate_limited_global", app=name, direction="out", target=target, status="denied")
        return 429, {"ok": False, "error": "limite global de envios do número (proteção contra ban)"}
    return 200, {"ok": True, "app": name, "to": target}


def sent(*, app: str, action: str, to: str, message_id: Optional[str], ok: bool, error: Optional[str] = None,
         bytes_: Optional[int] = None, latency_ms: Optional[int] = None, client_ref: Optional[str] = None) -> None:
    if message_id:
        db.execute("INSERT OR IGNORE INTO wa_sent_ids(message_id, ts) VALUES(?,?)", (message_id, time.time()))
    audit.record("whatsapp", "sent" if ok else "send_failed", app=app, direction="out", target=to, ref=message_id,
                 kind=action, bytes=bytes_, status="ok" if ok else "error", error=error, latency_ms=latency_ms)
    if ok and client_ref:
        from .audit import idem_put
        idem_put(app, f"wa:{client_ref}", {"message_id": message_id, "to": to})


# ---------- recebimento ----------

def unwrap(message: dict) -> dict:
    m = message or {}
    for _ in range(4):
        for w in WRAPPERS:
            if isinstance(m.get(w), dict) and isinstance(m[w].get("message"), dict):
                m = m[w]["message"]
                break
        else:
            break
    return m


def msg_type(message: dict) -> str:
    m = unwrap(message)
    for k in ("conversation", "extendedTextMessage"):
        if k in m:
            return "text"
    for k in m:
        if k.endswith("Message"):
            return k[:-7]
    return "unknown"


def receivers(chat_jid: str, self_ids: set[str]) -> list[dict]:
    out = []
    for a in registry.all_apps():
        if a["status"] != "active":
            continue
        wa = a["manifest"].get("whatsapp", {})
        if wa.get("webhook") and _allowed(wa.get("receive_from", []), chat_jid, self_ids):
            out.append(a)
    return out


def inbound(raw: dict, *, upsert_type: str, self_jid: Optional[str] = None, self_lid: Optional[str] = None) -> dict:
    """Uma mensagem vinda do sidecar. Só 'notify' é repassada; o resto (histórico, append) é ignorado."""
    key = raw.get("key") or {}
    mid, chat = key.get("id"), key.get("remoteJid")
    if not mid or not chat or chat == "status@broadcast":
        return {"routed": 0, "skipped": "sem id/chat ou status"}
    if upsert_type != "notify":
        return {"routed": 0, "skipped": f"upsert {upsert_type}"}
    if db.one("SELECT 1 FROM wa_sent_ids WHERE message_id=?", (mid,)):
        return {"routed": 0, "skipped": "eco de mensagem enviada pelo gateway"}
    cur = db.execute("INSERT OR IGNORE INTO wa_seen_ids(message_id, ts) VALUES(?,?)", (mid, time.time()))
    if cur.rowcount == 0:
        return {"routed": 0, "skipped": "duplicada"}
    message = unwrap(raw.get("message") or {})
    mtype = msg_type(raw.get("message") or {})
    apps = receivers(chat, _self_ids(self_jid, self_lid))
    if not apps:
        day = time.strftime("%Y-%m-%d")
        db.execute("INSERT INTO wa_unrouted_daily(day,chat_jid,n) VALUES(?,?,1) "
                   "ON CONFLICT(day,chat_jid) DO UPDATE SET n=n+1", (day, chat))
        return {"routed": 0}
    if any(k in message for k in MEDIA_KEYS):
        db.execute("INSERT OR REPLACE INTO wa_media_cache(message_id, chat_jid, raw, ts) VALUES(?,?,?,?)",
                   (mid, chat, json.dumps(raw, ensure_ascii=False), time.time()))
    audit.record("whatsapp", "received", direction="in", target=chat, ref=mid, kind=mtype)
    t = time.time()
    for a in apps:
        eid = str(uuid.uuid4())
        body = {"event_id": eid, "event": "message.received", "client": a["name"],
                "received_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "data": {"key": key, "pushName": raw.get("pushName"), "messageTimestamp": raw.get("messageTimestamp"),
                         "type": mtype, "message": message}}
        db.execute("INSERT INTO webhook_queue(event_id,app,url,body,message_id,chat_jid,status,attempts,next_at,"
                   "created_at,updated_at) VALUES(?,?,?,?,?,?,'pending',0,?,?,?)",
                   (eid, a["name"], a["manifest"]["whatsapp"]["webhook"]["url"],
                    json.dumps(body, ensure_ascii=False, default=str), mid, chat, t, t, t))
        audit.record("whatsapp", "forwarded", app=a["name"], direction="in", target=chat, ref=mid, kind=mtype)
    _wake.set()
    return {"routed": len(apps)}


# ---------- entrega de webhooks ----------

_wake = threading.Event()


def signature(token_hash: str, body: bytes) -> str:
    return "sha256=" + hmac.new(token_hash.encode(), body, hashlib.sha256).hexdigest()


def _deliver_one(row: dict) -> None:
    app = db.one("SELECT token_hash, status FROM apps WHERE name=?", (row["app"],))
    t = time.time()
    if not app or app["status"] != "active":
        db.execute("UPDATE webhook_queue SET status='dropped', body=NULL, last_error=?, updated_at=? WHERE event_id=?",
                   ("app removida ou bloqueada", t, row["event_id"]))
        return
    body = (row["body"] or "").encode()
    headers = {"Content-Type": "application/json", "X-Gateway-Event-Id": row["event_id"],
               "X-Gateway-Signature": signature(app["token_hash"], body)}
    attempts = row["attempts"] + 1
    t0 = time.time()
    try:
        r = _http.post(row["url"], content=body, headers=headers, timeout=15)
        code, err = r.status_code, None if r.status_code < 300 else f"HTTP {r.status_code}"
    except Exception as e:  # noqa: BLE001
        code, err = 0, str(e)[:200]
    lat = int((time.time() - t0) * 1000)
    if 200 <= code < 300:
        db.execute("UPDATE webhook_queue SET status='delivered', body=NULL, attempts=?, last_error=NULL, updated_at=?"
                   " WHERE event_id=?", (attempts, time.time(), row["event_id"]))
        audit.record("whatsapp", "webhook_delivered", app=row["app"], direction="in", target=row["chat_jid"],
                     ref=row["message_id"], latency_ms=lat)
    elif 400 <= code < 500 and code != 429:
        db.execute("UPDATE webhook_queue SET status='dropped', body=NULL, attempts=?, last_error=?, updated_at=?"
                   " WHERE event_id=?", (attempts, err, time.time(), row["event_id"]))
        audit.record("whatsapp", "webhook_dropped", app=row["app"], direction="in", target=row["chat_jid"],
                     ref=row["message_id"], status="error", error=err)
    elif attempts >= config.WEBHOOK_MAX_ATTEMPTS:
        db.execute("UPDATE webhook_queue SET status='dead', attempts=?, last_error=?, updated_at=? WHERE event_id=?",
                   (attempts, err, time.time(), row["event_id"]))
        audit.record("whatsapp", "webhook_dead", app=row["app"], direction="in", target=row["chat_jid"],
                     ref=row["message_id"], status="error", error=err)
        notify_admin(f"⚠️ Webhook da app *{row['app']}* morreu depois de {attempts} tentativas ({err}). "
                     f"Reenvie pelo painel.", key=f"dead:{row['app']}")
    else:
        delay = min(2 ** attempts, 600)
        db.execute("UPDATE webhook_queue SET attempts=?, next_at=?, last_error=?, updated_at=? WHERE event_id=?",
                   (attempts, time.time() + delay, err, time.time(), row["event_id"]))
        audit.record("whatsapp", "webhook_failed", app=row["app"], direction="in", target=row["chat_jid"],
                     ref=row["message_id"], status="retry", error=err)


def deliver_due(limit: int = 20) -> int:
    rows = db.query("SELECT * FROM webhook_queue WHERE status='pending' AND next_at<=? ORDER BY next_at LIMIT ?",
                    (time.time(), limit))
    for r in rows:
        _deliver_one(r)
    return len(rows)


def _delivery_loop():
    while True:
        try:
            n = deliver_due()
            if n == 0:
                _wake.wait(2.0)
                _wake.clear()
        except Exception:  # noqa: BLE001
            log.exception("erro na entrega de webhooks")
            time.sleep(2)


def start_delivery_worker() -> None:
    threading.Thread(target=_delivery_loop, daemon=True, name="gateway-webhooks").start()


def retry_dead(event_id: Optional[str] = None, app: Optional[str] = None) -> int:
    sql = "UPDATE webhook_queue SET status='pending', attempts=0, next_at=? WHERE status='dead' AND body IS NOT NULL"
    params: list[Any] = [time.time()]
    if event_id:
        sql += " AND event_id=?"
        params.append(event_id)
    if app:
        sql += " AND app=?"
        params.append(app)
    n = db.execute(sql, params).rowcount
    _wake.set()
    audit.record("whatsapp", "webhook_retry", app=app, ref=event_id, direction="admin", kind=str(n))
    return n


def queue_summary() -> dict:
    by = db.query("SELECT app, status, COUNT(*) n FROM webhook_queue GROUP BY app, status")
    recent = db.query("SELECT event_id, app, status, attempts, last_error, chat_jid, message_id, updated_at "
                      "FROM webhook_queue WHERE status IN ('pending','dead') ORDER BY updated_at DESC LIMIT 50")
    return {"counts": by, "open": recent}


def unrouted(days: int = 7) -> list[dict]:
    since = time.strftime("%Y-%m-%d", time.localtime(time.time() - days * 86400))
    return db.query("SELECT day, chat_jid, n FROM wa_unrouted_daily WHERE day>=? ORDER BY day DESC, n DESC", (since,))


# ---------- mídia ----------

def media_download(app: dict, message_id: str) -> tuple[int, dict]:
    row = db.one("SELECT chat_jid, raw FROM wa_media_cache WHERE message_id=?", (message_id,))
    if not row:
        return 404, {"ok": False, "error": "mídia não encontrada (expira em 24 h)"}
    st = sidecar_status()
    if not app.get("admin"):
        wa = app["manifest"].get("whatsapp", {})
        if not _allowed(wa.get("receive_from", []), row["chat_jid"], _self_ids(st.get("self_jid"), st.get("self_lid"))):
            audit.record("whatsapp", "denied_media", app=app["name"], target=row["chat_jid"], ref=message_id,
                         status="denied")
            return 403, {"ok": False, "error": "a app não recebe deste chat"}
    r = sidecar("POST", "/internal/media/download", json={"app": app["name"], "raw": json.loads(row["raw"])},
                timeout=300)
    data = r.json()
    audit.record("whatsapp", "media_downloaded", app=app["name"], target=row["chat_jid"], ref=message_id,
                 bytes=int((data.get("size_mb") or 0) * 1024 * 1024) or None,
                 status="ok" if r.status_code == 200 else "error", error=data.get("error"))
    return r.status_code, data


# ---------- grupo admin ----------

_notify_lock = threading.Lock()
_last_notify: dict[str, float] = {}


def admin_group() -> Optional[str]:
    return db.kv_get("wa_admin_group")


def notify_admin(text: str, key: Optional[str] = None, min_interval_s: float = 600) -> bool:
    """Comunicado no grupo admin. Mensagens iguais (mesma key) no máximo 1 a cada 10 min."""
    grp = admin_group()
    k = key or text[:80]
    with _notify_lock:
        if time.time() - _last_notify.get(k, 0) < min_interval_s:
            return False
        _last_notify[k] = time.time()
    if not grp:
        audit.record("whatsapp", "admin_notice_skipped", direction="admin", kind=k[:40], status="no_group")
        return False

    def _send():
        try:
            r = sidecar("POST", "/internal/send", json={"app": "gateway", "to": grp, "kind": "text",
                                                       "text": f"🛰️ *Gateway*\n{text}"}, timeout=60)
            ok = r.status_code == 200 and r.json().get("ok")
            mid = r.json().get("message_id") if ok else None
            sent(app="gateway", action="admin_notice", to=grp, message_id=mid, ok=bool(ok),
                 error=None if ok else r.text[:200])
        except Exception as e:  # noqa: BLE001
            audit.record("whatsapp", "admin_notice_failed", direction="admin", status="error", error=str(e))

    threading.Thread(target=_send, daemon=True).start()
    return True


def create_admin_group(subject: str = "Gateway · Admin") -> tuple[int, dict]:
    st = sidecar_status()
    if not st.get("connected"):
        return 503, {"ok": False, "error": "WhatsApp não conectado"}
    r = sidecar("POST", "/internal/group-create", json={"subject": subject}, timeout=60)
    data = r.json()
    if r.status_code == 200 and data.get("jid"):
        db.kv_set("wa_admin_group", data["jid"])
        audit.record("whatsapp", "admin_group_created", direction="admin", target=data["jid"])
    return r.status_code, data


def set_admin_group(jid: str) -> None:
    db.kv_set("wa_admin_group", jid)
    audit.record("whatsapp", "admin_group_set", direction="admin", target=jid)
