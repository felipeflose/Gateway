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
