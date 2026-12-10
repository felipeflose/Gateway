"""Fila de saída do WhatsApp (02/12/2026, pedido do Felipe: "você precisa dar as ferramentas para o gateway").

Antes: WhatsApp fora do ar → o envio falhava e alguém reenviava na mão (3 vídeos do Falador em 01/12).
Agora: com {"fila": true}, o Gateway guarda o envio e manda sozinho quando o WhatsApp volta, sem duplicar.
"""
import httpx

from gateway import db, registry, whatsapp
from tests.conftest import GROUP, manifest

SELF = "5511999990000@s.whatsapp.net"


class Sidecar:
    def __init__(self):
        self.conectado = False
        self.envios = []
        self.resposta = {"ok": True, "message_id": "M1"}

    def status(self):
        return {"connected": self.conectado, "status": "open" if self.conectado else "close", "self_jid": SELF}

    def __call__(self, method, path, **kw):
        assert path == "/internal/send"
        self.envios.append(kw["json"])
        return httpx.Response(200 if self.resposta.get("ok") else 500, json=self.resposta)


def _app(monkeypatch, tmp_path):
    sc = Sidecar()
    monkeypatch.setattr(whatsapp, "sidecar_status", sc.status)
    monkeypatch.setattr(whatsapp, "sidecar", sc)
    registry.register(manifest(whatsapp={"group": GROUP, "file_roots": [str(tmp_path)]}))
    return sc, registry.get("demo")


def test_whatsapp_fora_guarda_e_manda_quando_volta(monkeypatch, tmp_path):
    sc, app = _app(monkeypatch, tmp_path)
    video = tmp_path / "v.mp4"
    video.write_bytes(b"video")
    code, res = whatsapp.enviar(app, "video", {"video_path": str(video), "caption": "oi", "client_ref": "v1",
                                               "fila": True})
    assert code == 202 and res["ok"] and res["enfileirado"] and res["envio_id"]
    assert sc.envios == []
    assert whatsapp.enviar_pendentes() == 0          # ainda fora: nada sai
    sc.conectado = True
    assert whatsapp.enviar_pendentes() == 1
    assert len(sc.envios) == 1 and sc.envios[0]["video_path"] == str(video)
    row = db.one("SELECT status, message_id FROM wa_outbox WHERE envio_id=?", (res["envio_id"],))
    assert row == {"status": "enviado", "message_id": "M1"}
    assert whatsapp.enviar_pendentes() == 0          # não manda de novo


def test_mesmo_client_ref_nao_duplica(monkeypatch, tmp_path):
    sc, app = _app(monkeypatch, tmp_path)
    a = whatsapp.enviar(app, "text", {"text": "oi", "client_ref": "r1", "fila": True})[1]
    b = whatsapp.enviar(app, "text", {"text": "oi", "client_ref": "r1", "fila": True})[1]
    assert a["envio_id"] == b["envio_id"]
    sc.conectado = True
    whatsapp.enviar_pendentes()
    assert len(sc.envios) == 1
    code, c = whatsapp.enviar(app, "text", {"text": "oi", "client_ref": "r1", "fila": True})
    assert code == 200 and c.get("duplicate") and len(sc.envios) == 1   # já enviado: idempotência de sempre


def test_sem_fila_continua_como_antes(monkeypatch, tmp_path):
    sc, app = _app(monkeypatch, tmp_path)
    code, res = whatsapp.enviar(app, "text", {"text": "oi"})
    assert code == 503 and not res["ok"]
    assert db.one("SELECT COUNT(*) n FROM wa_outbox")["n"] == 0


def test_falha_certa_tenta_de_novo_e_morre_no_prazo(monkeypatch, tmp_path):
    sc, app = _app(monkeypatch, tmp_path)
    avisos = []
    monkeypatch.setattr(whatsapp, "notify_admin", lambda texto, **k: avisos.append(texto) or True)
    sc.conectado = True
    sc.resposta = {"ok": False, "error": "Unknown system error -11"}
    code, res = whatsapp.enviar(app, "text", {"text": "oi", "client_ref": "r2", "fila": True})
    assert code == 202 and res["enfileirado"]
    db.execute("UPDATE wa_outbox SET next_at=0, created_at=created_at-?", (whatsapp.OUTBOX_PRAZO_S + 1,))
    whatsapp.enviar_pendentes()
    assert db.one("SELECT status FROM wa_outbox")["status"] == "morto" and avisos


def test_timeout_no_envio_fica_incerto_e_nao_repete(monkeypatch, tmp_path):
    sc, app = _app(monkeypatch, tmp_path)
    whatsapp.enviar(app, "text", {"text": "oi", "client_ref": "r3", "fila": True})
    sc.conectado = True

    def caiu(*a, **k):
        raise httpx.ReadTimeout("timeout")
    monkeypatch.setattr(whatsapp, "sidecar", caiu)
    whatsapp.enviar_pendentes()
    assert db.one("SELECT status FROM wa_outbox")["status"] == "incerto"
    assert whatsapp.enviar_pendentes() == 0


def test_le_o_arquivo_antes_de_mandar(monkeypatch, tmp_path):
    sc, app = _app(monkeypatch, tmp_path)
    lidos = []
    monkeypatch.setattr(whatsapp, "_trazer_arquivo", lambda p: lidos.append(p))
    sc.conectado = True
    video = tmp_path / "v.mp4"
    video.write_bytes(b"video")
    whatsapp.enviar(app, "video", {"video_path": str(video)})
    assert lidos == [str(video)]
