"""Lei: todo agente pergunta ao Zeus; sem autorização não segue (Felipe, 24/12/2026)."""
from gateway import audit, whatsapp, zeus_haiku, zeus_ordem


def _juiz(monkeypatch, resposta):
    c = {"perguntas": [], "avisos": []}

    def juiz(texto, agente):
        c["perguntas"].append(texto)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta
    monkeypatch.setattr(zeus_haiku, "LIGADOS", ("haiku",))
    monkeypatch.setitem(zeus_haiku.JUIZES, "haiku", juiz)
    monkeypatch.setattr(audit, "record", lambda *a, **k: None)
    monkeypatch.setattr(whatsapp, "notify_admin", lambda texto, **k: c["avisos"].append(texto))
    return c


def test_zeus_manda_e_nao_avisa_quando_sabe(monkeypatch):
    c = _juiz(monkeypatch, {"aprova": False, "porque": "espere a fila esvaziar"})
    assert zeus_ordem.perguntar("hestia", "apagar cache") == {
        "aprova": False, "porque": "espere a fila esvaziar", "quem": "haiku"}
    assert "hestia" in c["perguntas"][0] and "apagar cache" in c["perguntas"][0] and c["avisos"] == []


def test_zeus_nao_sabe_entao_nega_e_hermes_avisa(monkeypatch):
    c = _juiz(monkeypatch, {"aprova": True, "porque": "NAO SEI: falta saber o dono"})
    r = zeus_ordem.perguntar("argos", "trocar a porta")
    assert r["aprova"] is False and len(c["avisos"]) == 1
    assert all(x in c["avisos"][0] for x in ("Hermes", "argos", "trocar a porta", "falta saber o dono"))


def test_sem_juiz_que_responda_nada_e_autorizado(monkeypatch):
    for ruim in ({"aprova": "sim"}, ["x"], RuntimeError("fora")):
        c = _juiz(monkeypatch, ruim)
        r = zeus_ordem.perguntar("argos", "varrer")
        assert (r["aprova"], r["quem"]) == (False, "ninguem") and len(c["avisos"]) == 1


def test_o_proprio_zeus_e_zeus_desligado_nao_perguntam(monkeypatch):
    c = _juiz(monkeypatch, {"aprova": False, "porque": "não"})
    assert zeus_ordem.perguntar("zeus", "julgar")["aprova"] is True
    monkeypatch.setattr(zeus_haiku, "LIGADOS", ())
    assert zeus_ordem.perguntar("hestia", "limpar")["aprova"] is True
    assert c["perguntas"] == [] and c["avisos"] == []
