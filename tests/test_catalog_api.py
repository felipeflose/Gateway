import json

import httpx
from fastapi.testclient import TestClient

from gateway import ai_queue, catalog, registry
from tests.conftest import manifest

ADMIN = {"Authorization": "Bearer admin-test"}


def test_roots_for_write():
    r = catalog.roots_for_write
    assert r("PUT", "/tables", {"name": "t", "databaseSchema": "falador_postgres.falador_db.public"}) == ["falador_postgres"]
    assert r("POST", "/tags", {"classification": "FaladorGovernanca", "name": "x"}) == ["FaladorGovernanca"]
    assert r("PUT", "/services/databaseServices", {"name": "falador_postgres"}) == ["falador_postgres"]
    assert r("POST", "/dataQuality/testCases/testCaseResults/falador_postgres.db.s.t.c", {}) == ["falador_postgres"]
    assert r("POST", "/dataQuality/testCases", {"entityLink": "<#E::table::svc.db.s.t>", "name": "c"}) == ["svc"]


def test_ownership_prefix_and_claim():
    registry.register(manifest("falador", catalog={"om_prefixes": ["falador"]}))
    registry.register(manifest("outra"))
    fal, out = registry.get("falador"), registry.get("outra")
    assert catalog.can_write(fal, ["falador_postgres"])[0]
    ok, why = catalog.can_write(out, ["falador_postgres"])
    assert not ok and "falador" in why
    assert catalog.can_write(out, ["Glossario_Novo"])[0]
    catalog.claim("outra", ["Glossario_Novo"])
    assert not catalog.can_write(fal, ["Glossario_Novo"])[0]
    assert catalog.can_write(out, ["gw_outra"])[0] and not catalog.can_write(fal, ["gw_outra"])[0]


def _client(monkeypatch, om_handler):
    from gateway import main
    monkeypatch.setattr(ai_queue, "_queue", ai_queue.AIQueue(ollama_url="http://x", start_worker=False))
    c = catalog.OMClient("http://om.test/api/v1")
    c._http = httpx.Client(transport=httpx.MockTransport(om_handler))
    c._token = "t"
    monkeypatch.setattr(catalog, "_om", c)
    monkeypatch.setattr(main.whatsapp, "notify_admin", lambda *a, **k: False)
    return TestClient(main.app)


def test_register_via_api_syncs_catalog_and_proxy_acl(monkeypatch):
    seen = []

    def om(req):
        seen.append((req.method, req.url.path, json.loads(req.content or b"{}")))
        return httpx.Response(200, json={"id": "1", "fullyQualifiedName": "x"})

    cl = _client(monkeypatch, om)
    r = cl.post("/v1/apps/register", json=manifest("novaapp"), headers=ADMIN)
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    assert r.json()["catalog_synced"]
    assert ("PUT", "/api/v1/services/pipelineServices") in [(m, p) for m, p, _ in seen]
    assert any(b.get("name") == "fluxo" and b.get("service") == "gw_novaapp" for _, _, b in seen)

    registry.register(manifest("falador", catalog={"om_prefixes": ["falador"]}))
    h = {"Authorization": f"Bearer {tok}"}
    r = cl.put("/v1/catalog/om/tables", headers=h,
               json={"name": "t", "databaseSchema": "falador_postgres.falador_db.public"})
    assert r.status_code == 403
    r = cl.put("/v1/catalog/om/tables", headers=h, json={"name": "t", "databaseSchema": "novaapp_pg.db.public"})
    assert r.status_code == 200
    assert cl.get("/v1/catalog/om/tables?limit=1", headers=h).status_code == 200
    assert cl.get("/v1/catalog/om/tables", headers={"Authorization": "Bearer nada"}).status_code == 401


def test_blocked_app_gets_403_everywhere(monkeypatch):
    cl = _client(monkeypatch, lambda r: httpx.Response(200, json={}))
    tok = cl.post("/v1/apps/register", json=manifest("x1"), headers=ADMIN).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert cl.get("/v1/me", headers=h).status_code == 200
    assert cl.post("/v1/apps/x1/block", headers=ADMIN).status_code == 200
    assert cl.get("/v1/me", headers=h).status_code == 403
    assert cl.post("/v1/ai/generate", headers=h, json={"model": "qwen2.5:7b", "prompt": "x"}).status_code == 403
    assert cl.post("/v1/apps/x1/unblock", headers=ADMIN).status_code == 200
    assert cl.get("/v1/me", headers=h).status_code == 200


def test_admin_required(monkeypatch):
    cl = _client(monkeypatch, lambda r: httpx.Response(200, json={}))
    assert cl.get("/v1/apps").status_code == 401
    assert cl.get("/v1/procs", headers={"Authorization": "Bearer errado"}).status_code == 401
    assert cl.post("/internal/whatsapp/authorize", json={}).status_code == 401
    assert cl.get("/").status_code == 200   # painel abre e pede o token


def test_short_whatsapp_drops_do_not_notify(monkeypatch):
    import time as _t
    from gateway import db, main
    cl = _client(monkeypatch, lambda r: httpx.Response(200, json={}))
    sent = []
    monkeypatch.setattr(main.whatsapp, "notify_admin", lambda text, **k: sent.append(text) or True)
    h = {"X-Internal-Token": "internal-test"}
    cl.post("/internal/whatsapp/event", json={"event": "session_lost", "error": "Stream Errored (ack)"}, headers=h)
    cl.post("/internal/whatsapp/event", json={"event": "session_connected"}, headers=h)
    assert sent == []                                           # queda curta: silêncio
    cl.post("/internal/whatsapp/event", json={"event": "session_lost", "error": "x"}, headers=h)
    db.kv_set("wa_lost_at", {"ts": _t.time() - 600, "error": "x"})
    cl.post("/internal/whatsapp/event", json={"event": "session_connected"}, headers=h)
    assert len(sent) == 1 and "10 min" in sent[0]               # queda longa: um aviso na volta


def test_openmetadata_fora_do_ar_da_503_e_lento_da_504(monkeypatch):
    """Antes: erro 500 com traceback no gateway.log (50 até 28/11/2026). Agora resposta limpa."""
    modo = {"erro": httpx.ConnectError("Connection refused")}

    def om(req):
        raise modo["erro"]

    cl = _client(monkeypatch, om)
    registry.register(manifest("falador", catalog={"om_prefixes": ["falador"]}))
    r = cl.get("/v1/catalog/om/system/version", headers=ADMIN)
    assert r.status_code == 503 and "indisponível" in r.json()["error"]
    modo["erro"] = httpx.ReadTimeout("timed out")
    r = cl.put("/v1/catalog/om/tables", headers=ADMIN, json={"name": "t", "databaseSchema": "falador_postgres.db.public"})
    assert r.status_code == 504


def test_log_grande_e_rotacionado_e_zerado_no_lugar(tmp_path):
    import gzip
    from gateway import disco
    log = tmp_path / "gateway.log"
    log.write_bytes(b"x" * 2048)
    (tmp_path / "pequeno.log").write_bytes(b"y" * 10)
    with open(log, "ab") as aberto:              # como o launchd: arquivo aberto em append
        assert disco.rotacionar_logs(tmp_path, max_mb=1 / 1024) == ["gateway.log"]
        aberto.write(b"novo\n"); aberto.flush()
    assert log.read_bytes() == b"novo\n"
    assert gzip.open(tmp_path / "gateway.log.1.gz").read() == b"x" * 2048
    assert (tmp_path / "pequeno.log").read_bytes() == b"y" * 10
    log.write_bytes(b"z" * 2048)
    disco.rotacionar_logs(tmp_path, max_mb=1 / 1024)
    assert gzip.open(tmp_path / "gateway.log.2.gz").read() == b"x" * 2048
    assert gzip.open(tmp_path / "gateway.log.1.gz").read() == b"z" * 2048


def test_mnemosine_auditoria_real_e_sincronizar_tudo(monkeypatch):
    """Mnemosine audita gaps reais no OpenMetadata (apps/bancos/tabelas/glossário Ω) e sincroniza tudo para 100%."""
    from gateway import mnemosine, socrates

    estado_om = {
        "pipelineServices": [],
        "pipelines": [],
        "databaseServices": [],
        "databases": [],
        "databaseSchemas": [],
        "tables": [],
        "glossaries": {},
        "glossaryTerms": [],
    }

    def om_handler(req: httpx.Request) -> httpx.Response:
        p = req.url.path.removeprefix("/api/v1")
        body = json.loads(req.content or b"{}") if req.content else {}
        if req.method == "GET":
            if p == "/system/version":
                return httpx.Response(200, json={"version": "1.6.0-test"})
            if p == "/services/pipelineServices":
                return httpx.Response(200, json={"data": estado_om["pipelineServices"], "paging": {"total": len(estado_om["pipelineServices"])}})
            if p == "/pipelines":
                return httpx.Response(200, json={"data": estado_om["pipelines"], "paging": {"total": len(estado_om["pipelines"])}})
            if p == "/services/databaseServices":
                return httpx.Response(200, json={"data": estado_om["databaseServices"], "paging": {"total": len(estado_om["databaseServices"])}})
            if p == "/tables":
                return httpx.Response(200, json={"data": estado_om["tables"], "paging": {"total": len(estado_om["tables"])}})
            if p == "/glossaries/name/Omega_Gateway":
                g = estado_om["glossaries"].get("Omega_Gateway")
                return httpx.Response(200, json=g) if g else httpx.Response(404, json={"message": "not found"})
            if p == "/glossaryTerms":
                return httpx.Response(200, json={"data": estado_om["glossaryTerms"], "paging": {"total": len(estado_om["glossaryTerms"])}})
            return httpx.Response(200, json={"data": []})

        if p == "/services/pipelineServices":
            nm = body["name"]
            estado_om["pipelineServices"] = [x for x in estado_om["pipelineServices"] if x["name"] != nm] + [{"name": nm, "fullyQualifiedName": nm}]
            return httpx.Response(200, json={"id": nm, "name": nm, "fullyQualifiedName": nm})
        if p == "/pipelines":
            fqn = f"{body['service']}.{body['name']}"
            estado_om["pipelines"] = [x for x in estado_om["pipelines"] if x["fullyQualifiedName"] != fqn] + [{"name": body["name"], "fullyQualifiedName": fqn}]
            return httpx.Response(200, json={"id": fqn, "fullyQualifiedName": fqn})
        if p == "/services/databaseServices":
            nm = body["name"]
            estado_om["databaseServices"] = [x for x in estado_om["databaseServices"] if x["name"] != nm] + [{"name": nm, "fullyQualifiedName": nm}]
            return httpx.Response(200, json={"id": nm, "name": nm, "fullyQualifiedName": nm})
        if p == "/databases":
            fqn = f"{body['service']}.{body['name']}"
            estado_om["databases"] = [x for x in estado_om["databases"] if x["fullyQualifiedName"] != fqn] + [{"name": body["name"], "fullyQualifiedName": fqn}]
            return httpx.Response(200, json={"id": fqn, "fullyQualifiedName": fqn})
        if p == "/databaseSchemas":
            fqn = f"{body['database']}.{body['name']}"
            estado_om["databaseSchemas"] = [x for x in estado_om["databaseSchemas"] if x["fullyQualifiedName"] != fqn] + [{"name": body["name"], "fullyQualifiedName": fqn}]
            return httpx.Response(200, json={"id": fqn, "fullyQualifiedName": fqn})
        if p == "/tables":
            for col in body.get("columns") or []:
                if col.get("dataType") in ("CHAR", "VARCHAR", "BINARY", "VARBINARY") and not col.get("dataLength"):
                    return httpx.Response(400, json={"code": 400, "message": "dataLength must not be null"})
            fqn = f"{body['databaseSchema']}.{body['name']}"
            estado_om["tables"] = [x for x in estado_om["tables"] if x["fullyQualifiedName"] != fqn] + [{"name": body["name"], "fullyQualifiedName": fqn}]
            return httpx.Response(200, json={"id": fqn, "fullyQualifiedName": fqn})
        if p == "/glossaries":
            nm = body["name"]
            estado_om["glossaries"][nm] = {"id": f"g_{nm}", "name": nm, "fullyQualifiedName": nm}
            return httpx.Response(200, json=estado_om["glossaries"][nm])
        if p == "/glossaryTerms":
            nm = body["name"]
            estado_om["glossaryTerms"] = [x for x in estado_om["glossaryTerms"] if x["name"] != nm] + [{"id": f"t_{nm}", "name": nm, "fullyQualifiedName": f"Omega_Gateway.{nm}"}]
            return httpx.Response(200, json={"id": f"t_{nm}", "name": nm})
        return httpx.Response(200, json={})

    cl = _client(monkeypatch, om_handler)
    monkeypatch.setattr(catalog.db, "usando_postgres", lambda: True)
    monkeypatch.setattr(catalog, "bancos_ecossistema", lambda: [{"db": "gateway_db", "service": "gateway_postgres", "description": "Hub"}])
    monkeypatch.setattr(catalog, "_tabelas_pg_com_colunas", lambda banco: {
        "audit_events": [{"name": "id", "dataType": "BIGINT"}],
        "apps": [{"name": "name", "dataType": "TEXT"}],
        "source_pdfs": [{"name": "pdf_bytes", "dataType": "BINARY", "dataLength": 1024}],
    })

    registry.register(manifest("falador", catalog={"om_prefixes": ["falador"], "pipelines": [{"name": "fluxo", "description": "vid"}]}))

    # Antes da sincronização integral: gaps reais aparecem e SLOs não dão falso verde
    r_aud1 = cl.get("/v1/mnemosine/auditoria-catalogo?forcar=1")
    assert r_aud1.status_code == 200
    d1 = r_aud1.json()
    assert d1["om_online"] is True
    assert d1["tudo_no_catalogo"] is False
    assert d1["tabelas_pg_total"] == 3 and d1["tabelas_no_om"] == 0
    assert "gateway" in d1["auditoria_real"]["apps_faltantes"]
    slos1 = {s["id"]: s for s in mnemosine.slos_agente(d1)["slos"]}
    assert slos1["cobertura_catalogo"]["ok"] is False
    assert slos1["cobertura_tabelas_om"]["ok"] is False

    # Executa POST /v1/admin/mnemosine/sincronizar-tudo (exige admin)
    assert cl.post("/v1/admin/mnemosine/sincronizar-tudo").status_code == 401
    r_sync = cl.post("/v1/admin/mnemosine/sincronizar-tudo", headers=ADMIN)
    assert r_sync.status_code == 200, r_sync.text
    ds = r_sync.json()
    assert ds["ok"] is True
    assert ds["tudo_no_catalogo"] is True
    assert ds["cobertura_total_pct"] == 100.0
    assert ds["tabelas_no_om"] == 3 and ds["tabelas_pg_total"] == 3

    # Após sincronizar: Mnemosine, SLOs e Sócrates confirmam 100%
    r_aud2 = cl.get("/v1/mnemosine/auditoria-catalogo?forcar=1")
    d2 = r_aud2.json()
    assert d2["tudo_no_catalogo"] is True
    assert d2["cobertura_tabelas_pct"] == 100.0
    assert d2["glossario_omega_ok"] is True
    slos2 = {s["id"]: s for s in mnemosine.slos_agente(d2)["slos"]}
    assert slos2["cobertura_catalogo"]["ok"] is True
    assert slos2["cobertura_tabelas_om"]["ok"] is True

    monkeypatch.setattr(socrates, "coletar_kpis_modelos_arsenal", lambda: [])
    foto = socrates.coletar_todos_kpis(pan={"agentes": [], "semideuses": [], "resumo_global": {}})
    k_mn = next((k for k in foto["kpis"] if k["kpi_id"] == "mnemosine:cobertura_integral"), None)
    assert k_mn is not None and k_mn["ok"] is True

