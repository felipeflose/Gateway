"""A resposta do Felipe no grupo admin chega ao Zeus (24/12/2026)."""
import uuid

from gateway import db, whatsapp, zeus_libera


def _msg(chat, texto):
    return {"key": {"id": uuid.uuid4().hex, "remoteJid": chat}, "message": {"conversation": texto}}


def test_so_o_grupo_admin_da_ordem(monkeypatch):
    db.kv_set("wa_admin_group", "adm@g.us")
    avisos = []
    monkeypatch.setattr(whatsapp, "notify_admin", lambda t, **k: avisos.append(t))
    r = whatsapp.inbound(_msg("adm@g.us", "Zeus libera argos"), upsert_type="notify")
    assert r == {"routed": 0, "zeus": True} and zeus_libera.liberado("argos") and len(avisos) == 1
    whatsapp.inbound(_msg("outro@g.us", "Zeus libera hermes"), upsert_type="notify")
    assert zeus_libera.liberado("hermes") is False and len(avisos) == 1
