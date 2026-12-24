"""A rota da fila passa pela porta do Zeus quando quem pede é app (24/12/2026)."""
import pytest

from gateway import ai_queue, main, zeus_porta


def test_app_negada_nao_entra_na_fila_e_admin_passa_direto(monkeypatch):
    enviados, portas = [], []

    class Parou(Exception):
        pass

    class Fila:
        def submit(self, a, **k):
            enviados.append(a["name"])
            raise Parou

    def nega(app, categoria, acao, agora=None):
        portas.append((app, categoria, acao))
        raise ai_queue.QueueDenied("Zeus: espere")
    monkeypatch.setattr(main, "_q", lambda: Fila())
    monkeypatch.setattr(zeus_porta, "passa", nega)
    corpo = {"prompt": "x", "model": "m", "category": "videos", "acao": "escrever"}
    with pytest.raises(ai_queue.QueueDenied):
        main._ai_submit({"name": "falador", "manifest": {}}, "generate", dict(corpo))
    with pytest.raises(Parou):
        main._ai_submit({"name": "admin", "admin": True, "manifest": {}}, "generate", dict(corpo))
    assert portas == [("falador", "videos", "escrever")] and enviados == ["admin"]
