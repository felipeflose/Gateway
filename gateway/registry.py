"""Registro de aplicações: manifesto, token, bloqueio. Sem registro não há token; sem token não há serviço."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from typing import Any, Optional

from . import audit, db

NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{1,40}$")
JID_RE = re.compile(r"^[0-9A-Za-z.\-]+@(g\.us|s\.whatsapp\.net|lid)$")


class ManifestError(ValueError):
    pass


def _list_of_str(v: Any, field: str) -> list[str]:
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ManifestError(f"'{field}' precisa ser lista de textos")
    return v


def validate_manifest(m: dict) -> dict:
    """Normaliza e valida. Devolve o manifesto com padrões preenchidos."""
    if not isinstance(m, dict):
        raise ManifestError("manifesto precisa ser um objeto JSON")
    name = m.get("name", "")
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise ManifestError("'name' obrigatório: minúsculas, números, - ou _, 2 a 41 caracteres")
    if name in ("admin", "gateway"):
        raise ManifestError(f"'{name}' é reservado")
    if not str(m.get("description", "")).strip():
        raise ManifestError("'description' obrigatória (é o que aparece no catálogo)")
    if not str(m.get("owner", "")).strip():
        raise ManifestError("'owner' obrigatório")

    procs = m.get("processes") or []
    if not isinstance(procs, list):
        raise ManifestError("'processes' precisa ser lista")
    for p in procs:
        if not isinstance(p, dict) or not (p.get("label") or p.get("match")):
            raise ManifestError("cada processo precisa de 'label' (launchd) ou 'match' (trecho da linha de comando)")
        if "port" in p and p["port"] is not None and not isinstance(p["port"], int):
            raise ManifestError("'port' precisa ser número")

    ai = dict(m.get("ai") or {})
    ai["providers"] = _list_of_str(ai.get("providers"), "ai.providers")
    ai["models"] = _list_of_str(ai.get("models"), "ai.models")
    ai.setdefault("category", name)
    ai.setdefault("priority", 4)
    ai.setdefault("max_calls_per_min", 30)
    if not isinstance(ai["priority"], int) or not 0 <= ai["priority"] <= 5:
        raise ManifestError("'ai.priority' de 0 (máxima) a 5")
    if ai.get("categories") is not None and not isinstance(ai["categories"], dict):
        raise ManifestError("'ai.categories' precisa ser objeto {categoria: prioridade}")

    wa = dict(m.get("whatsapp") or {})
    group = wa.get("group")
    if group and not JID_RE.match(group):
        raise ManifestError("'whatsapp.group' precisa ser um JID (…@g.us). Use scripts/gw invite-info <link>")
    for f in ("send_to", "receive_from", "file_roots"):
        wa[f] = _list_of_str(wa.get(f), f"whatsapp.{f}")
    if group:
        if not wa["send_to"]:
            wa["send_to"] = ["group"]
        if not wa.get("receive_from") and wa.get("webhook"):
            wa["receive_from"] = ["group"]
    for f in ("send_to", "receive_from"):
        wa[f] = [group if x == "group" else x for x in wa[f] if x != "group" or group]
        for x in wa[f]:
            if x not in ("self", "*") and not JID_RE.match(x):
                raise ManifestError(f"'whatsapp.{f}': '{x}' não é JID, 'self', 'group' ou '*'")
    wa.setdefault("rate_limit_per_min", 20)
    wh = wa.get("webhook")
    if wh is not None:
        if isinstance(wh, str):
            wh = {"url": wh}
        if not isinstance(wh, dict) or not str(wh.get("url", "")).startswith("http://127.0.0.1"):
            raise ManifestError("'whatsapp.webhook' precisa ser http://127.0.0.1:<porta>/…")
        wa["webhook"] = {"url": wh["url"]}

    cat = dict(m.get("catalog") or {})
    cat.setdefault("tables", [])
    cat.setdefault("pipelines", [])
    cat["om_prefixes"] = _list_of_str(cat.get("om_prefixes"), "catalog.om_prefixes") or [name]

    jr = m.get("jira")
    if jr is not None:
        if not isinstance(jr, dict) or not re.fullmatch(r"[A-Z][A-Z0-9]+", str(jr.get("project", ""))):
            raise ManifestError("'jira.project' precisa ser a chave do projeto (ex.: KAN)")
        jr = dict(jr)
        jr["parents"] = _list_of_str(jr.get("parents"), "jira.parents")
        jr["create_epics"] = bool(jr.get("create_epics", False))
        jr["max_cards"] = int(jr.get("max_cards", 40))

    dbm = m.get("database")
    if dbm is not None and dbm is not False:
        if not isinstance(dbm, dict) or not re.fullmatch(r"[a-z][a-z0-9_]{1,62}", str(dbm.get("name", ""))):
            raise ManifestError("'database' precisa ser {\"name\": \"<app>_db\"} (minúsculas, números e _) ou false")

    from .reinicio import validar as _validar_reinicio
    _validar_reinicio(m)          # bloco opcional "reinicio": reinício ocioso pelo Gateway (gateway/reinicio.py)

    out = dict(m)
    out.update(name=name, processes=procs, ai=ai, whatsapp=wa, catalog=cat)
    if jr is not None:
        out["jira"] = jr
    return out


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token(name: str) -> str:
    return f"gw_{name}_{secrets.token_urlsafe(24)}"


def register(manifest: dict, *, rotate_token: bool = False) -> tuple[dict, Optional[str]]:
    """Cria ou atualiza. Token novo só na criação ou com rotate_token. Devolve (app, token_ou_None)."""
    m = validate_manifest(manifest)
    t = time.time()
    existing = get(m["name"], todos=True)
    token = None
    if existing and existing["status"] == "sistema":
        raise ManifestError(f"'{m['name']}' é nome reservado do Gateway")
    if existing and existing["status"] == "removida":     # app que volta: mesma linha (o histórico continua ligado)
        token = new_token(m["name"])
        db.execute("UPDATE apps SET manifest=?, token_hash=?, status='active', updated_at=?, catalog_synced=0 "
                   "WHERE name=?", (json.dumps(m, ensure_ascii=False), _hash(token), t, m["name"]))
        audit.record("core", "app_registered", app=m["name"], direction="admin")
    elif existing is None:
        token = new_token(m["name"])
        db.execute("INSERT INTO apps(name,manifest,token_hash,status,created_at,updated_at) VALUES(?,?,?,?,?,?)",
                   (m["name"], json.dumps(m, ensure_ascii=False), _hash(token), "active", t, t))
        audit.record("core", "app_registered", app=m["name"], direction="admin")
    else:
        db.execute("UPDATE apps SET manifest=?, updated_at=?, catalog_synced=0 WHERE name=?",
                   (json.dumps(m, ensure_ascii=False), t, m["name"]))
        audit.record("core", "app_updated", app=m["name"], direction="admin")
        if rotate_token:
            token = rotate(m["name"])
    _invalidate()
    try:
        from . import omega
        omega.registrar_agente(
            m["name"],
            nome=f"Semideus ({m['name']})",
            icone="⚔️",
            pilar="apps_semideuses",
            categoria="semideus",
            criticidade=4.5,
            tab="semideuses",
            dependencias=["odisseu", "demeter", "egide", "argos", "cerbero"],
            persistir_banco=True,
        )
    except Exception:
        pass
    return get(m["name"]), token


def rotate(name: str) -> str:
    token = new_token(name)
    db.execute("UPDATE apps SET token_hash=?, updated_at=? WHERE name=?", (_hash(token), time.time(), name))
    audit.record("core", "token_rotated", app=name, direction="admin")
    _invalidate()
    return token


def set_status(name: str, status: str) -> None:
    assert status in ("active", "blocked")
    db.execute("UPDATE apps SET status=?, updated_at=? WHERE name=?", (status, time.time(), name))
    audit.record("core", "app_blocked" if status == "blocked" else "app_unblocked", app=name, direction="admin")
    _invalidate()


def delete(name: str) -> None:
    """Não apaga a linha: marca 'removida' e tira o token (o histórico da app continua ligado a ela no banco)."""
    db.execute("UPDATE apps SET status='removida', token_hash=NULL, updated_at=? WHERE name=? AND status <> 'sistema'",
               (time.time(), name))
    audit.record("core", "app_deleted", app=name, direction="admin")
    _invalidate()


def _row_to_app(r: dict) -> dict:
    m = json.loads(r["manifest"])
    return {"name": r["name"], "status": r["status"], "manifest": m, "created_at": r["created_at"],
            "updated_at": r["updated_at"], "catalog_synced": bool(r["catalog_synced"]),
            "catalog_error": r["catalog_error"]}


_FORA = ("removida", "sistema")      # linhas que existem só para ligar o histórico; não são apps de verdade


def get(name: str, todos: bool = False) -> Optional[dict]:
    r = db.one("SELECT * FROM apps WHERE name=?", (name,))
    if not r or (not todos and r["status"] in _FORA):
        return None
    return _row_to_app(r)


def all_apps() -> list[dict]:
    return [_row_to_app(r) for r in db.query("SELECT * FROM apps WHERE status NOT IN ('removida', 'sistema') "
                                             "ORDER BY name")]


# Cache token → app (invalidado a cada mudança)
_cache_lock = threading.Lock()
_cache: dict[str, str] = {}


def _invalidate() -> None:
    with _cache_lock:
        _cache.clear()


def app_for_token(token: str) -> Optional[dict]:
    if not token:
        return None
    h = _hash(token)
    with _cache_lock:
        if not _cache:
            for r in db.query("SELECT name, token_hash FROM apps"):
                if r["token_hash"]:
                    _cache[r["token_hash"]] = r["name"]
        name = next((n for hh, n in _cache.items() if hmac.compare_digest(hh, h)), None)
    return get(name) if name else None


# Limite por janela de 60 s
_rl_lock = threading.Lock()
_rl: dict[str, deque] = defaultdict(deque)


def rate_ok(key: str, per_min: int) -> bool:
    t = time.time()
    with _rl_lock:
        q = _rl[key]
        while q and t - q[0] > 60:
            q.popleft()
        if len(q) >= per_min:
            return False
        q.append(t)
        return True
