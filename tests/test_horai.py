"""⏳ Hórai: a dona da janela só observa, mede e avisa (Felipe, 24/12/2026)."""
from datetime import datetime

from gateway import db, horai, whatsapp, zeus_ordem


def ts(dia, h, m=0):
    return datetime(2026, 12, dia, h, m).timestamp()          # 21/12/2026 é segunda


def test_janelas():
    assert horai.janela(ts(23, 10)) == ("Dia", ts(23, 6, 30), ts(23, 18, 30))
    assert horai.janela(ts(23, 6, 29)) == ("Noite", ts(22, 18, 30), ts(23, 6, 30))
    assert horai.janela(ts(23, 18, 30)) == ("Noite", ts(23, 18, 30), ts(24, 6, 30))
    for quando in (ts(25, 18, 30), ts(26, 12), ts(27, 23), ts(28, 6, 29)):
        assert horai.janela(quando) == ("Fim de semana", ts(25, 18, 30), ts(28, 6, 30))
    assert horai.janela(ts(28, 6, 30))[0] == "Dia"


def _zeus(monkeypatch, aprova=True):
    ditos = []
    monkeypatch.setattr(zeus_ordem, "perguntar", lambda a, p: {"aprova": aprova})
    monkeypatch.setattr(whatsapp, "notify_admin", lambda t, key=None, **k: ditos.append(t) or True)
    db.kv_set(horai.KV, None)
    db.kv_set(horai.KV_AVISOS, [])
    return ditos


def test_avisa_uma_vez_na_abertura_e_na_virada(monkeypatch):
    ditos = _zeus(monkeypatch)
    assert horai.ronda(ts(23, 10)) == ["abriu"]
    assert horai.ronda(ts(23, 11)) == []
    assert horai.ronda(ts(23, 18, 31)) == ["fechou", "abriu"]
    assert "Iniciou a janela *Dia*" in ditos[0]
    assert "Fechou a janela *Dia*" in ditos[1] and "Entregas do Jano" in ditos[1]
    assert "Iniciou a janela *Noite*" in ditos[2] and len(ditos) == 3


def test_sem_autorizacao_do_zeus_nao_fala(monkeypatch):
    ditos = _zeus(monkeypatch, aprova=False)
    horai.ronda(ts(23, 10))
    assert ditos == []


def test_pelo_menos_cem_metricas_sem_repetir():
    m = horai.metricas(ts(23, 6, 30), ts(23, 18, 30))
    assert len(m) >= 100 and len({x["id"] for x in m}) == len(m)


def test_rota_e_pagina(monkeypatch):
    from fastapi.testclient import TestClient

    from gateway import auth, main
    main.app.dependency_overrides[auth.require_admin] = lambda: "admin"
    try:
        c = TestClient(main.app)
        d = c.get("/v1/horai").json()
        assert len(d["metricas"]) >= 100 and d["atual"]["nome"] and "por_hora" in d
        assert "VIEW_HORAI" in c.get("/static/horai_painel.js").text
        html = (horai.RAIZ / "gateway" / "panel.html").read_text(encoding="utf-8")
        assert '["horai","⏳ Hórai"]' in html and "horai:v=>window.VIEW_HORAI(v)" in html
    finally:
        main.app.dependency_overrides.pop(auth.require_admin, None)
