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
        js = c.get("/static/horai_painel.js").text
        assert "VIEW_HORAI" in js and "Horários pré-definidos" in js and "06:30 às 18:30" in js
        html = (horai.RAIZ / "gateway" / "panel.html").read_text(encoding="utf-8")
        assert '["horai","⏳ Hórai"]' in html and "horai:v=>window.VIEW_HORAI(v)" in html
        assert "/static/horai_painel.js?v=" in html and "/static/talos_painel.js?v=" in html
    finally:
        main.app.dependency_overrides.pop(auth.require_admin, None)


def _tarefa(i, app, categoria, quando, status="completed"):
    db.execute("INSERT INTO ai_tasks(task_id, category, status, finished_at, duration_s) VALUES(?,?,?,?,?)",
               (f"horai-{i}", categoria, status, quando, 36))


def test_separa_quem_e_de_quem():
    assert horai.de_quem("admin", "socrates") == horai.de_quem("gateway", "qualquer") == "gateway"
    assert horai.de_quem("admin", "sdlc") == "esteira"
    assert horai.de_quem("falador", "videos") == "apps"


def test_total_por_janela_da_atual_para_tras(monkeypatch):
    monkeypatch.setattr(horai, "_jano", lambda: [{"status": "promovido", "quando": ts(2, 10)}])
    db.execute("DELETE FROM ai_tasks")
    db.execute("DELETE FROM memoria_leituras")
    _tarefa(1, "x", "videos", ts(2, 10))
    _tarefa(2, "x", "socrates", ts(2, 20))
    w = horai.janelas(ts(2, 21))
    assert [x["nome"] for x in w[:2]] == ["Noite", "Dia"]
    assert w[0]["gateway"]["concluidas"] == 1 and w[1]["apps"]["concluidas"] == 1 and w[1]["jano"] == 1


def test_alerta_de_hora_cheia_sem_entrega_uma_vez(monkeypatch):
    ditos = _zeus(monkeypatch)
    monkeypatch.setattr(horai, "_jano", lambda: [])
    db.execute("DELETE FROM ai_tasks")
    db.kv_set(horai.KV_HORA, {})
    for i in range(horai.MUITAS):
        _tarefa(100 + i, "x", "socrates", ts(9, 10, 5))
    assert horai.alerta_hora(ts(9, 11, 1)) is True
    assert horai.alerta_hora(ts(9, 11, 2)) is False
    assert "nenhuma entrega" in ditos[0] and len(ditos) == 1


def test_horai_conta_cards_do_agy_em_totais_e_por_hora(monkeypatch):
    monkeypatch.setattr(horai, "_jano", lambda: [])
    db.execute("DELETE FROM ai_tasks")
    db.kv_set("sdlc_partes", [
        {"alvo": "KAN-1", "parte": 1, "volta": 1, "modelo": "agy/claude-sonnet-5-5-low", "ok": True, "segundos": 36, "quando": ts(10, 14, 15)},
        {"alvo": "KAN-2", "parte": 1, "volta": 1, "modelo": "agy/claude-opus-5-5-medium", "ok": False, "segundos": 60, "quando": ts(10, 14, 30)},
        {"alvo": "KAN-3", "parte": 1, "volta": 1, "modelo": "qwen2.5-coder:14b", "ok": True, "segundos": 120, "quando": ts(10, 14, 40)},
    ])
    try:
        t = horai.totais(ts(10, 14, 0), ts(10, 15, 0))
        assert t["esteira"]["concluidas"] == 1 and t["esteira"]["falhas"] == 1
        ph = horai.por_hora(ts(10, 14, 0), ts(10, 15, 0))
        assert len(ph) == 1 and ph[0]["esteira"] == 1 and ph[0]["respostas"] == 1
    finally:
        db.kv_set("sdlc_partes", [])
