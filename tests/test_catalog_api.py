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
