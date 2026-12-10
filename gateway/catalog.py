"""Catálogo (OpenMetadata). As credenciais ficam só aqui; apps escrevem só no que é delas.

Dono de uma entidade = a "raiz" do FQN dela (primeiro segmento: serviço, classificação, glossário, domínio...).
Uma raiz pertence a uma app se casa com um `catalog.om_prefixes` dela, ou se a app foi a primeira a escrevê-la
(fica registrada em `kv` como `om_owner:<raiz>`). Leitura é livre para qualquer app registrada.
"""
from __future__ import annotations

import base64
import json
import logging
import re
import threading
import time
from typing import Any, Optional

import httpx

from . import audit, config, db, registry

log = logging.getLogger("gateway.catalog")

_TYPE_PATH = {"table": "tables", "pipeline": "pipelines", "topic": "topics", "dashboard": "dashboards",
              "mlmodel": "mlmodels", "container": "containers", "storedProcedure": "storedProcedures",
              "database": "databases", "databaseSchema": "databaseSchemas", "searchIndex": "searchIndexes"}
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def _root(fqn: Optional[str]) -> Optional[str]:
    if not fqn or not isinstance(fqn, str):
        return None
    fqn = fqn.strip()
    if fqn.startswith('"'):
        end = fqn.find('"', 1)
        return fqn[1:end] if end > 0 else fqn.strip('"')
    return fqn.split(".")[0] or None


class OMClient:
    def __init__(self, base_url: str = config.OPENMETADATA_URL):
        self.base = base_url.rstrip("/")
        self._token: Optional[str] = None
        self._lock = threading.Lock()
        self._http = httpx.Client(timeout=20)

    def healthy(self) -> tuple[bool, str]:
        try:
            r = self._http.get(f"{self.base}/system/version", timeout=3)
            if r.status_code == 200:
                return True, r.json().get("version", "ok")
            return r.status_code == 401, f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            return False, str(e)[:200]

    def _login(self) -> Optional[str]:
        pwd = base64.b64encode(config.OPENMETADATA_PASSWORD.encode()).decode()
        try:
            r = self._http.post(f"{self.base}/users/login",
                                json={"email": config.OPENMETADATA_USER, "password": pwd}, timeout=10)
            if r.status_code == 200:
                self._token = r.json().get("accessToken")
        except Exception as e:  # noqa: BLE001
            log.warning("login OpenMetadata falhou: %s", e)
        return self._token

    def request(self, method: str, path: str, *, params: Any = None, json_body: Any = None,
                content: Optional[bytes] = None, headers: Optional[dict] = None) -> httpx.Response:
        with self._lock:
            if not self._token:
                self._login()
        h = {"Content-Type": "application/json", **(headers or {})}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        url = f"{self.base}{path}"
        r = self._http.request(method, url, params=params, json=json_body, content=content, headers=h)
        if r.status_code == 401:
            with self._lock:
                self._login()
            h["Authorization"] = f"Bearer {self._token}"
            r = self._http.request(method, url, params=params, json=json_body, content=content, headers=h)
        return r

    def fqn_of(self, etype: str, eid: str) -> Optional[str]:
        p = _TYPE_PATH.get(etype, etype + "s")
        try:
            r = self.request("GET", f"/{p}/{eid}")
            if r.status_code == 200:
                return r.json().get("fullyQualifiedName")
        except Exception:  # noqa: BLE001
            pass
        return None


_om: Optional[OMClient] = None


def om() -> OMClient:
    global _om
    if _om is None:
        _om = OMClient()
    return _om


# ---------- donos ----------

def owner_of(root: str) -> Optional[str]:
    low = root.lower()
    for a in registry.all_apps():
        for p in a["manifest"].get("catalog", {}).get("om_prefixes", []):
            if low.startswith(p.lower()):
                return a["name"]
    if low.startswith("gw_"):
        return low[3:]
    return db.kv_get(f"om_owner:{low}")


def can_write(app: dict, roots: list[str]) -> tuple[bool, str]:
    if app.get("admin"):
        return True, ""
    if not roots:
        return False, "não deu para identificar a entidade (sem nome/FQN no corpo nem no caminho)"
    for r in roots:
        o = owner_of(r)
        if o and o != app["name"]:
            return False, f"'{r}' pertence à app '{o}'"
    return True, ""


def claim(app: str, roots: list[str]) -> None:
    for r in roots:
        if not owner_of(r):
            db.kv_set(f"om_owner:{r.lower()}", app)


def roots_for_write(method: str, path: str, body: Any) -> list[str]:
    """Raízes tocadas por uma escrita (POST/PUT/PATCH/DELETE)."""
    roots: list[str] = []
    segs = [s for s in path.strip("/").split("/") if s]
    if "name" in segs:
        i = segs.index("name")
        if i + 1 < len(segs):
            roots.append(_root(segs[i + 1]))
    if "testCaseResults" in segs:
        i = segs.index("testCaseResults")
        if i + 1 < len(segs):
            roots.append(_root(segs[i + 1]))
    if segs and segs[-1] and UUID_RE.match(segs[-1]) and len(segs) >= 2:
        etype = segs[-2]
        inv = {v: k for k, v in _TYPE_PATH.items()}
        fqn = om().fqn_of(inv.get(etype, etype.rstrip("s")), segs[-1])
        roots.append(_root(fqn))
    if isinstance(body, dict):
        if path.strip("/").startswith("lineage") and isinstance(body.get("edge"), dict):
            for side in ("fromEntity", "toEntity"):
                ent = body["edge"].get(side) or {}
                fqn = ent.get("fullyQualifiedName") or (ent.get("id") and om().fqn_of(ent.get("type", "table"), ent["id"]))
                roots.append(_root(fqn))
            # lineage: basta um dos lados ser da app; o outro pode ser de terceiros (leitura)
            return [r for r in roots if r][:2]
        for k in ("fullyQualifiedName", "service", "database", "databaseSchema", "classification", "glossary",
                  "parent", "domain"):
            v = body.get(k)
            if isinstance(v, dict):
                v = v.get("fullyQualifiedName") or v.get("name")
            if isinstance(v, str):
                roots.append(_root(v))
        link = body.get("entityLink")
        if isinstance(link, str):
            m = re.match(r"<#E::\w+::([^>]+)>", link)
            if m:
                roots.append(_root(m.group(1)))
        if not [r for r in roots if r] and isinstance(body.get("name"), str):
            roots.append(_root(body["name"]))
    return list(dict.fromkeys(r for r in roots if r))


def proxy(app: dict, method: str, path: str, params: Any, body_bytes: bytes) -> tuple[int, bytes, str]:
    method = method.upper()
    path = "/" + path.lstrip("/")
    body = None
    if body_bytes:
        try:
            body = json.loads(body_bytes)
        except Exception:  # noqa: BLE001
            body = None
    t0 = time.time()
    if method != "GET":
        roots = roots_for_write(method, path, body)
        if path.strip("/").startswith("lineage"):
            ok = app.get("admin") or any(owner_of(r) in (None, app["name"]) for r in roots)
            why = "" if ok else f"nenhum lado da linhagem pertence à app ({roots})"
        else:
            ok, why = can_write(app, roots)
        if not ok:
            audit.record("catalog", "denied_write", app=app["name"], target=",".join(roots)[:200], kind=method,
                         status="denied", error=why)
            return 403, json.dumps({"error": f"escrita negada: {why}"}).encode(), "application/json"
        if not path.strip("/").startswith("lineage"):
            claim(app["name"], roots)
    try:
        r = om().request(method, path, params=params, content=body_bytes or None)
    except httpx.HTTPError as e:
        # OpenMetadata fora do ar ou lento: resposta limpa (503/504) em vez de erro 500 com traceback no log
        # (50 tracebacks no gateway.log até 28/11/2026). A app trata como "tente depois".
        code = 504 if isinstance(e, httpx.TimeoutException) else 503
        if method != "GET":
            audit.record("catalog", "om_write", app=app["name"], target=path[:200], kind=method, status="error",
                         error=f"OpenMetadata indisponível ({type(e).__name__})",
                         latency_ms=int((time.time() - t0) * 1000))
        return code, json.dumps({"error": f"OpenMetadata indisponível: {type(e).__name__}"}).encode(), \
            "application/json"
    if method != "GET":
        audit.record("catalog", "om_write", app=app["name"], target=path[:200], kind=method,
                     status="ok" if r.status_code < 400 else "error",
                     error=None if r.status_code < 400 else f"HTTP {r.status_code}",
                     latency_ms=int((time.time() - t0) * 1000))
    return r.status_code, r.content, r.headers.get("content-type", "application/json")


# ---------- alto nível ----------

def _ok(r: httpx.Response) -> bool:
    return r.status_code in (200, 201, 409)


def sync_app(app: dict) -> tuple[bool, str]:
    """Garante no OpenMetadata o PipelineService gw_<app> e os pipelines declarados."""
    m = app["manifest"]
    name = app["name"]
    svc = f"gw_{name}"
    ai = m.get("ai", {})
    wa = m.get("whatsapp", {})
    desc = (f"{m.get('description', '')}\n\n"
            f"**Dono:** {m.get('owner')} · **Repo:** `{m.get('repo_path', '-')}`\n\n"
            f"**IA:** {', '.join(ai.get('providers') or []) or 'não usa'} — modelos: "
            f"{', '.join(ai.get('models') or []) or '-'}\n\n"
            f"**WhatsApp:** grupo `{wa.get('group') or '-'}`\n\n"
            + (f"**Jira:** [{m['jira_epic']}](https://feelipflose.atlassian.net/browse/{m['jira_epic']})\n\n"
               if m.get("jira_epic") else "")
            + "_Registrado pelo Gateway._")
    try:
        r = om().request("PUT", "/services/pipelineServices", json_body={
            "name": svc, "serviceType": "CustomPipeline", "description": desc,
            "connection": {"config": {"type": "CustomPipeline"}}})
        if not _ok(r):
            raise RuntimeError(f"service HTTP {r.status_code}: {r.text[:200]}")
        for p in m.get("catalog", {}).get("pipelines", []):
            body = {"name": p["name"], "service": svc, "description": p.get("description", ""),
                    "displayName": p.get("display_name") or p["name"]}
            if p.get("tasks"):
                body["tasks"] = [{"name": t["name"], "description": t.get("description", ""),
                                  "downstreamTasks": t.get("downstream", [])} for t in p["tasks"]]
            r2 = om().request("PUT", "/pipelines", json_body=body)
            if not _ok(r2):
                raise RuntimeError(f"pipeline {p['name']} HTTP {r2.status_code}: {r2.text[:200]}")
        db.execute("UPDATE apps SET catalog_synced=1, catalog_error=NULL WHERE name=?", (name,))
        audit.record("catalog", "app_synced", app=name, target=svc)
        return True, ""
    except Exception as e:  # noqa: BLE001
        db.execute("UPDATE apps SET catalog_synced=0, catalog_error=? WHERE name=?", (str(e)[:300], name))
        audit.record("catalog", "app_sync_failed", app=name, target=svc, status="error", error=str(e))
        return False, str(e)


def register_table(app: dict, *, service: str, database: str, schema: str, table: dict,
                   service_type: str = "Postgres") -> tuple[bool, str]:
    ok, why = can_write(app, [service])
    if not ok:
        return False, why
    claim(app["name"], [service])
    steps = [
        ("PUT", "/services/databaseServices", {"name": service, "serviceType": service_type,
                                               "connection": {"config": {"type": service_type}}}),
        ("PUT", "/databases", {"name": database, "service": service}),
        ("PUT", "/databaseSchemas", {"name": schema, "database": f"{service}.{database}"}),
        ("PUT", "/tables", {"name": table["name"], "databaseSchema": f"{service}.{database}.{schema}",
                            "description": table.get("description", ""),
                            "columns": [{"name": c["name"], "dataType": c.get("type", "STRING").upper(),
                                         "description": c.get("description", "")}
                                        for c in table.get("columns", [])] or
                                       [{"name": "id", "dataType": "STRING"}]}),
    ]
    for method, path, body in steps:
        r = om().request(method, path, json_body=body)
        if not _ok(r):
            return False, f"{path} HTTP {r.status_code}: {r.text[:200]}"
    audit.record("catalog", "table_registered", app=app["name"], target=f"{service}.{database}.{schema}.{table['name']}")
    return True, ""


def add_lineage(app: dict, from_fqn: str, from_type: str, to_fqn: str, to_type: str,
                description: str = "", pipeline_fqn: Optional[str] = None) -> tuple[bool, str]:
    roots = [_root(from_fqn), _root(to_fqn)]
    if not app.get("admin") and not any(owner_of(r) in (None, app["name"]) for r in roots if r):
        return False, "nenhum lado da linhagem pertence à app"
    ids = []
    for fqn, t in ((from_fqn, from_type), (to_fqn, to_type)):
        r = om().request("GET", f"/{_TYPE_PATH.get(t, t + 's')}/name/{fqn}")
        if r.status_code != 200:
            return False, f"{t} '{fqn}' não existe no catálogo"
        ids.append(r.json()["id"])
    details: dict = {"description": description or f"registrado por {app['name']} via Gateway", "source": "Manual"}
    if pipeline_fqn:
        pr = om().request("GET", f"/pipelines/name/{pipeline_fqn}")
        if pr.status_code == 200:
            details["pipeline"] = {"id": pr.json()["id"], "type": "pipeline"}
    r = om().request("PUT", "/lineage", json_body={"edge": {
        "fromEntity": {"id": ids[0], "type": from_type}, "toEntity": {"id": ids[1], "type": to_type},
        "lineageDetails": details}})
    audit.record("catalog", "lineage_added", app=app["name"], target=f"{from_fqn}->{to_fqn}",
                 status="ok" if _ok(r) else "error")
    return _ok(r), "" if _ok(r) else f"HTTP {r.status_code}"


def search(q: str, index: str = "all", size: int = 20) -> list[dict]:
    idx = {"all": "dataAsset", "table": "table_search_index", "pipeline": "pipeline_search_index"}.get(index, index)
    r = om().request("GET", "/search/query", params={"q": q or "*", "index": idx, "size": size})
    if r.status_code != 200:
        return []
    out = []
    for h in r.json().get("hits", {}).get("hits", []):
        s = h.get("_source", {})
        out.append({"name": s.get("name"), "fqn": s.get("fullyQualifiedName"), "type": s.get("entityType"),
                    "description": (s.get("description") or "")[:300], "owner": owner_of(_root(s.get("fullyQualifiedName")) or "")})
    return out


def overview() -> dict:
    ok, ver = om().healthy()
    apps = registry.all_apps()
    return {"online": ok, "version": ver, "url": config.OPENMETADATA_URL.replace("/api/v1", ""),
            "apps": [{"name": a["name"], "synced": a["catalog_synced"], "error": a["catalog_error"]} for a in apps]}
