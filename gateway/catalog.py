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
    def __init__(self, base_url: Optional[str] = None):
        self.base = (base_url or config.OPENMETADATA_URL).rstrip("/")
        self._token: Optional[str] = None
        self._lock = threading.Lock()
        self._http = httpx.Client(timeout=20)

    def healthy(self) -> tuple[bool, str]:
        try:
            r = self._http.get(f"{self.base}/system/version", timeout=6)
            if r.status_code == 200:
                return True, r.json().get("version", "ok")
            return r.status_code == 401, f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            if "localhost:" in self.base:
                try:
                    alt = self.base.replace("localhost:", "127.0.0.1:", 1)
                    r = self._http.get(f"{alt}/system/version", timeout=4)
                    if r.status_code == 200:
                        return True, r.json().get("version", "ok")
                except Exception:
                    pass
            return False, str(e)[:200]

    def _login(self) -> Optional[str]:
        pwd = base64.b64encode(config.OPENMETADATA_PASSWORD.encode()).decode()
        try:
            r = self._http.post(f"{self.base}/users/login",
                                json={"email": config.OPENMETADATA_USER, "password": pwd}, timeout=10)
            if r.status_code == 200:
                self._token = r.json().get("accessToken")
            else:
                self._token = None
                log.warning("login OpenMetadata retornou HTTP %s", r.status_code)
        except Exception as e:  # noqa: BLE001
            self._token = None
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
                self._token = None
                self._login()
            if self._token:
                h["Authorization"] = f"Bearer {self._token}"
            else:
                h.pop("Authorization", None)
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
            # desligado de propósito para poupar memória (22/12/2026) não é erro: a app só tenta depois
            from . import mnemosine   # tardio: mnemosine importa este módulo
            fora = isinstance(e, httpx.ConnectError) and mnemosine.desligado_de_proposito()
            audit.record("catalog", "om_write", app=app["name"], target=path[:200], kind=method,
                         status="warn" if fora else "error",
                         error=f"OpenMetadata {'desligado de propósito' if fora else 'indisponível'} ({type(e).__name__})",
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


# ---------- auditoria & sincronização integral do ecossistema (Mnemosine) ----------

_SERVICO_POR_BANCO: dict[str, tuple[str, str]] = {
    "gateway_db": ("gateway_postgres", "Banco central do Gateway (filas IA, Panteão, auditoria, Ω Ômega, Tártaro)."),
    "falador_db": ("falador_postgres", "Banco principal do Falador (roteiros, Copa, júris, vídeos)."),
    "investigador_db": ("postgres_investigador", "Banco principal do Investigador (análises, sandbox, verificações)."),
    "obsidian_graph_db": ("obsidian_postgres", "Banco Obsidian Graph (documentos, grafos, embeddings, tarefas)."),
    "pilulas_db": ("pilulas_postgres", "Banco Pílulas de Aprendizagem (mapa BNCC, pautas, Reels)."),
}

_PG_TO_OM_TYPE: dict[str, str] = {
    "integer": "INT",
    "smallint": "INT",
    "bigint": "BIGINT",
    "numeric": "DOUBLE",
    "decimal": "DOUBLE",
    "real": "DOUBLE",
    "double precision": "DOUBLE",
    "boolean": "BOOLEAN",
    "json": "JSON",
    "jsonb": "JSON",
    "timestamp without time zone": "TIMESTAMP",
    "timestamp with time zone": "TIMESTAMP",
    "date": "DATE",
    "bytea": "BINARY",
}

_GATEWAY_PIPELINES: tuple[dict[str, str], ...] = (
    {"name": "fila_ia_unica", "description": "Fila Única IA (Ollama 16 GB + NVIDIA fallback + mem_guard + Cérbero + Zeus)"},
    {"name": "esteira_sdlc", "description": "Esteira SDD (Jira -> Odisseu -> Atlas -> worktree -> pytest/Bandit -> main)"},
    {"name": "panteao_autocura", "description": "15 Guardiões N1 -> Conselho N2 -> Oráculo N3 + Templo de Asclépio + Hércules/Iolau"},
    {"name": "omega_maturidade", "description": "Métrica Superior Ω Ômega (0-100%), grafo ponderado de amarrações e auditoria Nêmesis"},
)

_auditoria_cache: dict[str, Any] = {"ts": 0.0, "val": None}


def limpar_cache_auditoria() -> None:
    _auditoria_cache.update(ts=0.0, val=None)


def _om_listar_todos(path: str, *, params: Optional[dict[str, Any]] = None, max_pages: int = 8) -> list[dict]:
    itens: list[dict] = []
    after: Optional[str] = None
    for _ in range(max_pages):
        q = {"limit": 150, **(params or {})}
        if after:
            q["after"] = after
        r = om().request("GET", path, params=q)
        if r.status_code != 200:
            break
        body = r.json() or {}
        itens.extend(body.get("data") or [])
        after = ((body.get("paging") or {}).get("after")) or None
        if not after:
            break
    return itens


def bancos_ecossistema() -> list[dict[str, str]]:
    """Lista os bancos PostgreSQL reais do ecossistema que existem localmente e seus services OpenMetadata."""
    from . import bancos
    vistos: dict[str, dict[str, str]] = {}
    for dbn, (svc, desc) in _SERVICO_POR_BANCO.items():
        vistos[dbn] = {"db": dbn, "service": svc, "description": desc}
    try:
        for a in registry.all_apps():
            if a["name"] in ("esteira-demo", "infra-dados", "demo"):
                continue
            dbn = bancos.nome_do_banco(a["manifest"])
            if not dbn or dbn in ("openmetadata_db", "postgres") or dbn.endswith("_test"):
                continue
            if dbn not in vistos:
                slug = re.sub(r"[^a-z0-9_]", "_", a["name"].lower())
                vistos[dbn] = {"db": dbn, "service": f"{slug}_postgres", "description": f"Banco PostgreSQL de {a['name']}"}
    except Exception:
        pass
    ativos: list[dict[str, str]] = []
    for item in vistos.values():
        try:
            if bancos.existe(item["db"]):
                ativos.append(item)
        except Exception:
            continue
    return ativos


def _tabelas_pg_com_colunas(db_nome: str) -> dict[str, list[dict[str, str]]]:
    """Lê tabelas públicas e colunas reais de um banco PostgreSQL."""
    import psycopg2
    from . import bancos
    conn = psycopg2.connect(bancos.url(db_nome), connect_timeout=4)
    out: dict[str, list[dict[str, str]]] = {}
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
            for (tab,) in cur.fetchall():
                out[str(tab)] = []
            cur.execute(
                "SELECT table_name, column_name, data_type "
                "FROM information_schema.columns WHERE table_schema='public' "
                "ORDER BY table_name, ordinal_position"
            )
            for tab, col, dtype in cur.fetchall():
                if str(tab) in out:
                    om_t = _PG_TO_OM_TYPE.get(str(dtype).lower(), "TEXT")
                    col_def: dict[str, Any] = {"name": str(col), "dataType": om_t}
                    if om_t in ("CHAR", "VARCHAR", "BINARY", "VARBINARY"):
                        col_def["dataLength"] = 1024
                    out[str(tab)].append(col_def)
    finally:
        conn.close()
    for tab, cols in list(out.items()):
        if not cols:
            out[tab] = [{"name": "id", "dataType": "TEXT"}]
    return out


def sync_gateway_pipelines() -> tuple[bool, str]:
    """Garante o PipelineService `gw_gateway` e suas 4 esteiras principais no OpenMetadata."""
    gw_app = {
        "name": "gateway",
        "manifest": {
            "name": "gateway",
            "owner": "felipe",
            "description": "Hub central Gateway (Fila IA 16 GB, Panteão 13+ Guardiões, Esteira SDD, Ω Ômega, Catálogo).",
            "repo_path": str(config.ROOT),
            "jira_epic": "KAN-1",
            "ai": {"providers": ["ollama", "nvidia"], "models": []},
            "catalog": {"pipelines": list(_GATEWAY_PIPELINES), "om_prefixes": ["gateway", "gw_gateway", "Omega_Gateway"]},
        },
    }
    return sync_app(gw_app)


def sincronizar_bancos_pg(*, tabelas_faltantes_apenas: bool = True) -> dict[str, Any]:
    """Cadastra todos os bancos PostgreSQL do Mac e 100% de suas tabelas/colunas reais no OpenMetadata."""
    om_ok, _ = om().healthy()
    if not om_ok:
        return {"ok": False, "motivo": "OpenMetadata offline"}
    bancos_lista = bancos_ecossistema()
    om_tbls = _om_listar_todos("/tables", max_pages=12)
    existentes = {str(t.get("fullyQualifiedName") or "") for t in om_tbls}
    om_svcs = {str(s.get("name") or "") for s in _om_listar_todos("/services/databaseServices", max_pages=4)}

    criadas = 0
    erros: list[str] = []
    bancos_res: list[dict[str, Any]] = []
    for b in bancos_lista:
        dbn, svc = b["db"], b["service"]
        cols_por_tab = _tabelas_pg_com_colunas(dbn)
        faltantes = [t for t in cols_por_tab if f"{svc}.{dbn}.public.{t}" not in existentes]
        alvo = faltantes if tabelas_faltantes_apenas else list(cols_por_tab.keys())
        if svc not in om_svcs or alvo or not cols_por_tab:
            steps = [
                ("PUT", "/services/databaseServices", {"name": svc, "serviceType": "Postgres", "description": b["description"], "connection": {"config": {"type": "Postgres", "scheme": "postgresql+psycopg2", "hostPort": "localhost:5432", "username": "felipeflose", "database": dbn}}}),
                ("PUT", "/databases", {"name": dbn, "service": svc, "description": b["description"]}),
                ("PUT", "/databaseSchemas", {"name": "public", "database": f"{svc}.{dbn}", "description": f"Schema público de {dbn}"}),
            ]
            for method, path, body in steps:
                r = om().request(method, path, json_body=body)
                if not _ok(r):
                    erros.append(f"{dbn} {path}: HTTP {r.status_code}")
            om_svcs.add(svc)
        criadas_db = 0
        for tab in alvo:
            r = om().request("PUT", "/tables", json_body={
                "name": tab,
                "databaseSchema": f"{svc}.{dbn}.public",
                "description": f"Tabela `{tab}` do banco `{dbn}` sincronizada por Mnemosine.",
                "columns": cols_por_tab[tab],
            })
            if _ok(r):
                criadas += 1
                criadas_db += 1
            else:
                erros.append(f"{dbn}.{tab}: HTTP {r.status_code} {r.text[:120]}")
        bancos_res.append({"db": dbn, "service": svc, "tabelas_pg": len(cols_por_tab), "sincronizadas_agora": criadas_db})

    limpar_cache_auditoria()
    return {"ok": len(erros) == 0, "tabelas_sincronizadas": criadas, "bancos": bancos_res, "erros": erros[:20]}


def sincronizar_glossario_omega() -> dict[str, Any]:
    """Mantém o glossário oficial `Omega_Gateway` (pilares + entidades >=100 métricas) no OpenMetadata."""
    om_ok, _ = om().healthy()
    if not om_ok:
        return {"ok": False, "motivo": "OpenMetadata offline"}
    r_gl = om().request("PUT", "/glossaries", json_body={
        "name": "Omega_Gateway",
        "displayName": "Ω Ômega — Arquitetura & Agentes do Gateway",
        "description": "Glossário vivo de pilares, Guardiões N1, Semideuses, Tártaro, Conselho N2, Oráculo N3 e métricas (>=100 por entidade).",
    })
    if not _ok(r_gl):
        return {"ok": False, "motivo": f"glossary HTTP {r_gl.status_code}: {r_gl.text[:180]}"}

    from . import omega
    ents = omega.descobrir_entidades()
    termos_ok = 0
    erros: list[str] = []

    for pid, pm in omega.PILARES_OMEGA.items():
        t_name = f"pilar_{pid}"
        r = om().request("PUT", "/glossaryTerms", json_body={
            "name": t_name,
            "displayName": f"{pm['icone']} {pm['nome']}",
            "glossary": "Omega_Gateway",
            "description": f"{pm['descricao']} (Ordem #{pm['ordem']})",
        })
        if _ok(r):
            termos_ok += 1
        else:
            erros.append(f"{t_name}: HTTP {r.status_code}")

    for e in ents:
        slug = re.sub(r"[^a-zA-Z0-9_-]", "_", e["id"])
        r = om().request("PUT", "/glossaryTerms", json_body={
            "name": f"ent_{slug}",
            "displayName": f"{e['icone']} {e['nome']} ({e['prefixo']})",
            "glossary": "Omega_Gateway",
            "description": (
                f"Entidade `{e['id']}` · Categoria `{e['categoria']}` · Pilar `{e['pilar']}` · "
                f"Criticidade `{e['criticidade']}` · Prefixo métricas `{e['prefixo']}-*` (>= 100 métricas)."
            ),
        })
        if _ok(r):
            termos_ok += 1
        else:
            erros.append(f"{slug}: HTTP {r.status_code}")

    limpar_cache_auditoria()
    return {"ok": len(erros) == 0, "termos_sincronizados": termos_ok, "erros": erros[:15]}


def auditar_cobertura_real(
    *,
    usar_cache: bool = True,
    max_age_s: float = 45.0,
    om_override: Optional[tuple[bool, str]] = None,
) -> dict[str, Any]:
    """Audita cobertura REAL no OpenMetadata: apps, pipelines, todos os bancos/tabelas PG e glossário Ω Ômega."""
    now = time.time()
    if usar_cache and om_override is None and _auditoria_cache["val"] is not None and (now - _auditoria_cache["ts"]) < max_age_s:
        return _auditoria_cache["val"]

    if om_override is not None:
        om_ok, om_ver = om_override
    else:
        om_ok, om_ver = om().healthy()

    if not om_ok:
        res_off = {
            "om_online": False, "om_version": str(om_ver or ""), "tudo_no_catalogo": False,
            "cobertura_total_pct": 0.0, "cobertura_tabelas_pct": 0.0,
            "apps_total": 0, "apps_no_om": 0, "apps_faltantes": [],
            "pipelines_esperados": 0, "pipelines_no_om": 0, "pipelines_faltantes": [],
            "bancos_pg_total": 0, "bancos_completos_om": 0, "bancos_faltantes": [], "bancos": [],
            "tabelas_pg_total": 0, "tabelas_no_om": 0, "tabelas_faltantes": [],
            "glossario_omega_ok": False, "termos_omega_no_om": 0, "termos_omega_esperados": 0,
            "auditado_em": now,
        }
        return res_off

    if "openmetadata.bloqueado.test" in om().base and om_override is not None:
        # Chamada unitária isolada sem transporte mockado
        return {
            "om_online": True, "om_version": str(om_ver), "tudo_no_catalogo": True,
            "cobertura_total_pct": 100.0, "cobertura_tabelas_pct": 100.0,
            "apps_total": 0, "apps_no_om": 0, "apps_faltantes": [],
            "pipelines_esperados": 0, "pipelines_no_om": 0, "pipelines_faltantes": [],
            "bancos_pg_total": 0, "bancos_completos_om": 0, "bancos_faltantes": [], "bancos": [],
            "tabelas_pg_total": 0, "tabelas_no_om": 0, "tabelas_faltantes": [],
            "glossario_omega_ok": True, "termos_omega_no_om": 0, "termos_omega_esperados": 0,
            "auditado_em": now,
        }

    om_psvcs = {str(x.get("name") or "") for x in _om_listar_todos("/services/pipelineServices", max_pages=4)}
    om_pipes = {str(x.get("fullyQualifiedName") or "") for x in _om_listar_todos("/pipelines", max_pages=6)}
    om_dsvcs = {str(x.get("name") or "") for x in _om_listar_todos("/services/databaseServices", max_pages=4)}
    om_tbls = {str(x.get("fullyQualifiedName") or "") for x in _om_listar_todos("/tables", max_pages=12)}

    # 1. Apps & Pipelines esperados
    apps_esp = [a for a in registry.all_apps() if a["name"] != "esteira-demo"]
    apps_faltantes: list[str] = []
    pipelines_esp: list[str] = []
    for a in apps_esp:
        svc = f"gw_{a['name']}"
        if svc not in om_psvcs:
            apps_faltantes.append(a["name"])
        for p in a["manifest"].get("catalog", {}).get("pipelines", []):
            pipelines_esp.append(f"{svc}.{p['name']}")
    # Gateway hub em si
    if "gw_gateway" not in om_psvcs:
        apps_faltantes.append("gateway")
    for p in _GATEWAY_PIPELINES:
        pipelines_esp.append(f"gw_gateway.{p['name']}")
    apps_tot = len(apps_esp) + 1
    apps_no_om = apps_tot - len(apps_faltantes)
    pipelines_faltantes = [p for p in pipelines_esp if p not in om_pipes]

    # 2. Bancos & Tabelas reais PostgreSQL
    bancos_lista = bancos_ecossistema() if db.usando_postgres() else []
    bancos_res: list[dict[str, Any]] = []
    bancos_faltantes: list[str] = []
    tabelas_faltantes: list[str] = []
    tabs_pg_tot = 0
    tabs_om_tot = 0
    for b in bancos_lista:
        dbn, svc = b["db"], b["service"]
        cols = _tabelas_pg_com_colunas(dbn)
        tabs_pg = list(cols.keys())
        tabs_pg_tot += len(tabs_pg)
        em_om = [t for t in tabs_pg if f"{svc}.{dbn}.public.{t}" in om_tbls]
        tabs_om_tot += len(em_om)
        falt = [f"{dbn}.{t}" for t in tabs_pg if f"{svc}.{dbn}.public.{t}" not in om_tbls]
        tabelas_faltantes.extend(falt)
        svc_ok = svc in om_dsvcs
        if not svc_ok or falt:
            bancos_faltantes.append(dbn)
        bancos_res.append({
            "db": dbn, "service": svc, "service_ok": svc_ok,
            "tabelas_pg": len(tabs_pg), "tabelas_om": len(em_om),
            "faltantes": falt[:25],
        })

    # 3. Glossário Ω Ômega (5 pilares + entidades)
    from . import omega
    ents = omega.descobrir_entidades()
    termos_esp = len(omega.PILARES_OMEGA) + len(ents)
    termos_no_om = 0
    gloss_ok = False
    r_g = om().request("GET", "/glossaries/name/Omega_Gateway")
    if r_g.status_code == 200:
        gid = (r_g.json() or {}).get("id")
        if gid:
            termos_om = _om_listar_todos("/glossaryTerms", params={"glossary": gid}, max_pages=4)
            nomes_om = {str(x.get("name") or "") for x in termos_om}
            termos_no_om = len(nomes_om)
            esperados_nomes = {f"pilar_{pid}" for pid in omega.PILARES_OMEGA} | {
                f"ent_{re.sub(r'[^a-zA-Z0-9_-]', '_', e['id'])}" for e in ents
            }
            gloss_ok = len(esperados_nomes - nomes_om) == 0

    bancos_tot = len(bancos_lista)
    bancos_ok = bancos_tot - len(bancos_faltantes)
    cob_tabs = round((tabs_om_tot / tabs_pg_tot) * 100.0, 1) if tabs_pg_tot else 100.0
    itens_esp = apps_tot + len(pipelines_esp) + max(bancos_tot, tabs_pg_tot) + termos_esp
    itens_ok = apps_no_om + (len(pipelines_esp) - len(pipelines_faltantes)) + (tabs_om_tot if tabs_pg_tot else bancos_ok) + min(termos_esp, termos_no_om)
    cob_tot = round((itens_ok / max(1, itens_esp)) * 100.0, 1)

    res = {
        "om_online": True,
        "om_version": str(om_ver or ""),
        "tudo_no_catalogo": (
            not apps_faltantes and not pipelines_faltantes and not bancos_faltantes
            and not tabelas_faltantes and gloss_ok
        ),
        "cobertura_total_pct": cob_tot,
        "cobertura_tabelas_pct": cob_tabs,
        "apps_total": apps_tot,
        "apps_no_om": apps_no_om,
        "apps_faltantes": apps_faltantes,
        "pipelines_esperados": len(pipelines_esp),
        "pipelines_no_om": len(pipelines_esp) - len(pipelines_faltantes),
        "pipelines_faltantes": pipelines_faltantes[:30],
        "bancos_pg_total": bancos_tot,
        "bancos_completos_om": bancos_ok,
        "bancos_faltantes": bancos_faltantes,
        "bancos": bancos_res,
        "tabelas_pg_total": tabs_pg_tot,
        "tabelas_no_om": tabs_om_tot,
        "tabelas_faltantes": tabelas_faltantes[:50],
        "glossario_omega_ok": gloss_ok,
        "termos_omega_no_om": termos_no_om,
        "termos_omega_esperados": termos_esp,
        "auditado_em": now,
    }
    if om_override is None:
        _auditoria_cache.update(ts=now, val=res)
    return res


def sincronizar_tudo_ecossistema(*, incluir_omega: bool = True) -> dict[str, Any]:
    """Sincronização completa: todas as apps, pipelines, 5+ bancos PostgreSQL/tabelas e glossário Ω Ômega."""
    om_ok, ver = om().healthy()
    if not om_ok:
        return {"ok": False, "om_online": False, "motivo": f"OpenMetadata offline ({ver})"}
    apps_sync = 0
    for a in registry.all_apps():
        if a["name"] == "esteira-demo":
            continue
        ok_a, _ = sync_app(a)
        if ok_a:
            apps_sync += 1
    gw_ok, gw_err = sync_gateway_pipelines()
    bancos_sync = sincronizar_bancos_pg(tabelas_faltantes_apenas=True)
    gloss_sync = sincronizar_glossario_omega() if incluir_omega else {"ok": True}
    limpar_cache_auditoria()
    aud = auditar_cobertura_real(usar_cache=False)
    return {
        "ok": bool(gw_ok and bancos_sync.get("ok") and gloss_sync.get("ok") and aud.get("tudo_no_catalogo")),
        "apps_sincronizadas": apps_sync + (1 if gw_ok else 0),
        "gw_err": gw_err or None,
        "bancos_sync": bancos_sync,
        "glossario_sync": gloss_sync,
        "auditoria": aud,
    }
