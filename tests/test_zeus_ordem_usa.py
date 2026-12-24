"""Antes de gastar um juiz, o Zeus olha a liberação do Felipe e a skill (24/12/2026)."""
from gateway import audit, whatsapp, zeus_haiku, zeus_libera, zeus_ordem, zeus_respostas


def _sem_juiz(monkeypatch, liberado, resposta):
    avisos = []

    def juiz(texto, agente):
        raise AssertionError("não era para chamar juiz")
    monkeypatch.setattr(zeus_haiku, "LIGADOS", ("haiku",))
    monkeypatch.setitem(zeus_haiku.JUIZES, "haiku", juiz)
    monkeypatch.setattr(audit, "record", lambda *a, **k: None)
    monkeypatch.setattr(whatsapp, "notify_admin", lambda t, **k: avisos.append(t))
    monkeypatch.setattr(zeus_libera, "liberado", lambda a, agora=None: liberado)
    monkeypatch.setattr(zeus_respostas, "consultar", lambda a, p: resposta)
    return avisos


def test_liberado_pelo_felipe(monkeypatch):
    _sem_juiz(monkeypatch, True, None)
    assert zeus_ordem.perguntar("argos", "x") == {"aprova": True, "porque": "liberado pelo Felipe", "quem": "felipe"}


def test_skill_responde_sem_juiz(monkeypatch):
    avisos = _sem_juiz(monkeypatch, False, {"aprova": True, "porque": "faça", "quem": "respostas"})
    assert zeus_ordem.perguntar("argos", "x")["quem"] == "respostas" and avisos == []


def test_skill_diz_felipe_entao_avisa_como_responder(monkeypatch):
    avisos = _sem_juiz(monkeypatch, False, {"aprova": False, "porque": "NAO SEI: só o Felipe decide", "quem": "respostas"})
    assert zeus_ordem.perguntar("hestia", "apagar dado")["aprova"] is False
    assert len(avisos) == 1 and "Zeus libera hestia" in avisos[0]
