import json
import os

import httpx

from gateway import db, registry, whatsapp
from tests.conftest import GROUP, OTHER, manifest

SELF = "5511999990000@s.whatsapp.net"
SELF_LID = "123456789012345@lid"


def _auth(token, to=None, file_path=None, action="text"):
    return whatsapp.authorize(token=token, action=action, to=to, file_path=file_path, self_jid=SELF, self_lid=SELF_LID)


def test_send_acl_chat_and_default():
    _, tok = registry.register(manifest())
    code, res = _auth(tok)
    assert code == 200 and res["to"] == GROUP           # destino padrão = grupo da app
    code, res = _auth(tok, to=OTHER)
    assert code == 403
    code, res = _auth("errado", to=GROUP)
    assert code == 401


def test_self_matches_phone_and_lid():
    _, tok = registry.register(manifest(whatsapp={"group": GROUP, "send_to": ["self"]}))
    assert _auth(tok, to="self")[0] == 200
    assert _auth(tok, to=SELF_LID)[0] == 200
    assert _auth(tok, to="5511999990000")[0] == 200
    assert _auth(tok, to=GROUP)[0] == 403


def test_file_roots_realpath(tmp_path):
    root = tmp_path / "ok"
    root.mkdir()
    (root / "a.mp4").write_bytes(b"x")
    outside = tmp_path / "segredo.txt"
    outside.write_text("x")
    os.symlink(outside, root / "link.txt")
    _, tok = registry.register(manifest(whatsapp={"group": GROUP, "file_roots": [str(root)]}))
    assert _auth(tok, file_path=str(root / "a.mp4"), action="video")[0] == 200
    assert _auth(tok, file_path=str(outside), action="document")[0] == 403
    assert _auth(tok, file_path=str(root / "link.txt"), action="document")[0] == 403   # symlink escapa → negado
    assert _auth(tok, file_path=str(root / ".." / "segredo.txt"), action="document")[0] == 403


def test_blocked_app_denied():
    _, tok = registry.register(manifest())
    registry.set_status("demo", "blocked")
    assert _auth(tok)[0] == 403


def test_rate_limit_per_app():
    _, tok = registry.register(manifest(whatsapp={"group": GROUP, "rate_limit_per_min": 2}))
    assert _auth(tok)[0] == 200 and _auth(tok)[0] == 200
    assert _auth(tok)[0] == 429


def _msg(mid, chat=GROUP, text="oi", from_me=True):
    return {"key": {"id": mid, "remoteJid": chat, "fromMe": from_me},
            "message": {"ephemeralMessage": {"message": {"conversation": text}}}, "pushName": "F"}


def test_inbound_routing_dedupe_echo_and_unrouted():
    registry.register(manifest("a1"))
    registry.register(manifest("a2"))
    registry.register(manifest("a3", whatsapp={"group": OTHER, "webhook": "http://127.0.0.1:9/h"}))
    r = whatsapp.inbound(_msg("M1"), upsert_type="notify", self_jid=SELF)
    assert r["routed"] == 2                                   # a1 e a2 recebem; a3 não
    assert whatsapp.inbound(_msg("M1"), upsert_type="notify")["skipped"] == "duplicada"
    assert whatsapp.inbound(_msg("M2"), upsert_type="append")["routed"] == 0     # histórico na reconexão
    db.execute("INSERT INTO wa_sent_ids VALUES('M3', 0)")
    assert "eco" in whatsapp.inbound(_msg("M3"), upsert_type="notify")["skipped"]
    assert whatsapp.inbound(_msg("M4", chat="999@g.us"), upsert_type="notify")["routed"] == 0
    assert db.one("SELECT n FROM wa_unrouted_daily WHERE chat_jid='999@g.us'")["n"] == 1
    rows = db.query("SELECT * FROM webhook_queue")
    assert len(rows) == 2
    body = json.loads(rows[0]["body"])
    assert body["data"]["message"] == {"conversation": "oi"}   # desembrulhado
    # auditoria sem conteúdo
    for e in db.query("SELECT * FROM audit_events"):
        assert "oi" not in json.dumps(e)


def test_webhook_signature_retry_and_drop(monkeypatch):
    _, tok = registry.register(manifest())
    whatsapp.inbound(_msg("W1"), upsert_type="notify")
    calls = []

    def handler(req: httpx.Request):
        calls.append(req)
        return httpx.Response(500 if len(calls) == 1 else 200)

    monkeypatch.setattr(whatsapp, "_http", httpx.Client(transport=httpx.MockTransport(handler)))
    whatsapp.deliver_due()
    row = db.one("SELECT * FROM webhook_queue")
    assert row["status"] == "pending" and row["attempts"] == 1 and row["next_at"] > 0
    db.execute("UPDATE webhook_queue SET next_at=0")
    whatsapp.deliver_due()
    row = db.one("SELECT * FROM webhook_queue")
    assert row["status"] == "delivered" and row["body"] is None   # corpo apagado após entrega
    import hashlib, hmac  # noqa: E401
    key = hashlib.sha256(tok.encode()).hexdigest()
    req = calls[-1]
    expected = "sha256=" + hmac.new(key.encode(), req.content, hashlib.sha256).hexdigest()
    assert req.headers["X-Gateway-Signature"] == expected

    whatsapp.inbound(_msg("W2"), upsert_type="notify")
    monkeypatch.setattr(whatsapp, "_http", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(400))))
    whatsapp.deliver_due()
    assert db.one("SELECT status FROM webhook_queue WHERE message_id='W2'")["status"] == "dropped"


def test_webhook_dead_after_max_and_retry(monkeypatch):
    registry.register(manifest())
    whatsapp.inbound(_msg("D1"), upsert_type="notify")
    monkeypatch.setattr(whatsapp, "_http", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))))
    monkeypatch.setattr(whatsapp.config, "WEBHOOK_MAX_ATTEMPTS", 3)
    for _ in range(3):
        db.execute("UPDATE webhook_queue SET next_at=0")
        whatsapp.deliver_due()
    assert db.one("SELECT status FROM webhook_queue")["status"] == "dead"
    assert whatsapp.retry_dead(app="demo") == 1
    assert db.one("SELECT status FROM webhook_queue")["status"] == "pending"


def test_media_download_acl(monkeypatch):
    _, tok = registry.register(manifest("a1"))
    registry.register(manifest("a2", whatsapp={"group": OTHER, "webhook": "http://127.0.0.1:9/h"}))
    raw = {"key": {"id": "V1", "remoteJid": GROUP}, "message": {"videoMessage": {"url": "x", "mediaKey": "k"}}}
    whatsapp.inbound(raw, upsert_type="notify")
    monkeypatch.setattr(whatsapp, "sidecar_status", lambda: {"connected": True, "self_jid": SELF})
    monkeypatch.setattr(whatsapp, "sidecar", lambda *a, **k: httpx.Response(200, json={"ok": True, "path": "/x.mp4"}))
    assert whatsapp.media_download(registry.get("a1"), "V1")[0] == 200
    assert whatsapp.media_download(registry.get("a2"), "V1")[0] == 403


def test_append_recente_e_entregue_e_historico_antigo_nao():
    """29/11/2026: depois de uma reconexão o WhatsApp entregou 73 mensagens atrasadas como 'append'; eram descartadas."""
    import time as _t
    registry.register(manifest("a1"))
    agora = int(_t.time())
    recente = {**_msg("AP1"), "messageTimestamp": agora - 3600}
    assert whatsapp.inbound(recente, upsert_type="append")["routed"] == 1
    long_pb = {**_msg("AP2"), "messageTimestamp": {"low": agora - 60, "high": 0, "unsigned": True}}
    assert whatsapp.inbound(long_pb, upsert_type="append")["routed"] == 1
    antiga = {**_msg("AP3"), "messageTimestamp": agora - 5 * 86400}
    assert whatsapp.inbound(antiga, upsert_type="append")["routed"] == 0
    assert whatsapp.inbound(recente, upsert_type="append")["skipped"] == "duplicada"
