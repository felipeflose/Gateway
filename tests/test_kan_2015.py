"""Testes do card KAN-2015: KPI '⚡ Hermes · Webhooks Falhos' não conta dead/failed expirados sem body."""
from __future__ import annotations

import time

from gateway import atlas, db, hermes


def _slo_wh_falhos(saude: dict | None = None) -> dict:
    av = hermes.slos_agente(saude)
    return next(s for s in av["slos"] if s["id"] == "wh_falhos")


def test_wh_falhos_ignora_dead_e_failed_expirados_sem_body(monkeypatch):
    """Registros dead/failed com body=NULL (expirados pela retenção) não mantêm wh_falhos > 0 nem são apagados."""
    db.execute(
        "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) "
        "VALUES('investigador', '{}', 'active', 0, 0)"
    )
    agora = time.time()
    antigo = agora - 12 * 86400
    for idx, status in enumerate(("dead", "dead", "failed"), start=1):
        db.execute(
            "INSERT INTO webhook_queue(event_id, app, url, body, message_id, chat_jid, status, attempts, next_at, last_error, created_at, updated_at) "
            "VALUES(?, 'investigador', 'http://127.0.0.1:8020/webhook/gateway', NULL, ?, 'g@g.us', ?, 8, ?, '[Errno 61] Connection refused', ?, ?)",
            (f"wh_exp_{idx}", f"m{idx}", status, antigo, antigo, antigo),
        )

    monkeypatch.setattr(hermes.procs, "is_running", lambda p: True, raising=False)
    monkeypatch.setattr(
        hermes.registry,
        "all_apps",
        lambda: [{"name": "investigador", "status": "active", "manifest": {"processes": [{"label": "com.flose.investigador"}]}}],
    )

    saude = hermes.coletar_saude(agora=agora)
    assert saude["wh_falhos"] == 0
    slo = _slo_wh_falhos(saude)
    assert slo["valor"] == 0
    assert slo["ok"] is True

    r = hermes.rodar_ciclo(agora=agora)
    assert r["ok"] is True
    assert r["saude"]["wh_falhos"] == 0
    assert atlas.listar_delegacoes(origem="hermes") == []

    # Nenhum registro real foi apagado nem teve status alterado
    rows = db.query("SELECT event_id, status, body FROM webhook_queue ORDER BY event_id")
    assert [(row["event_id"], row["status"], row["body"]) for row in rows] == [
        ("wh_exp_1", "dead", None),
        ("wh_exp_2", "dead", None),
        ("wh_exp_3", "failed", None),
    ]


def test_wh_falhos_conta_dead_recuperavel_e_zera_apos_autocura(monkeypatch):
    """Webhooks dead com body preenchido continuam sendo contados e zeram após a autocura do Hermes."""
    db.execute(
        "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) "
        "VALUES('investigador', '{}', 'active', 0, 0)"
    )
    agora = time.time()
    db.execute(
        "INSERT INTO webhook_queue(event_id, app, url, body, message_id, chat_jid, status, attempts, next_at, last_error, created_at, updated_at) "
        "VALUES('wh_rec_1', 'investigador', 'http://127.0.0.1:8020/webhook/gateway', '{\"ok\":1}', 'm1', 'g@g.us', 'dead', 8, ?, '[Errno 61] Connection refused', ?, ?)",
        (agora - 60, agora - 120, agora - 60),
    )

    monkeypatch.setattr(hermes.procs, "is_running", lambda p: True, raising=False)
    monkeypatch.setattr(
        hermes.registry,
        "all_apps",
        lambda: [{"name": "investigador", "status": "active", "manifest": {"processes": [{"label": "com.flose.investigador"}]}}],
    )

    assert hermes.coletar_saude(agora=agora)["wh_falhos"] == 1
    r = hermes.rodar_ciclo(agora=agora)
    assert r["saude"]["wh_falhos"] == 0
    assert _slo_wh_falhos(r["saude"])["valor"] == 0
    assert _slo_wh_falhos(r["saude"])["ok"] is True


def test_wh_falhos_sem_falhas_continua_zero():
    """Regressão: sem falhas (fila vazia ou apenas pending/delivered), o indicador permanece 0."""
    db.execute(
        "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) "
        "VALUES('demo', '{}', 'active', 0, 0)"
    )
    agora = time.time()
    assert hermes.coletar_saude(agora=agora)["wh_falhos"] == 0
    assert _slo_wh_falhos()["valor"] == 0

    db.execute(
        "INSERT INTO webhook_queue(event_id, app, url, body, message_id, chat_jid, status, attempts, next_at, last_error, created_at, updated_at) "
        "VALUES('wh_pend_1', 'demo', 'http://127.0.0.1:9/hook', '{\"ok\":1}', 'm1', 'g@g.us', 'pending', 0, ?, NULL, ?, ?)",
        (agora, agora, agora),
    )
    db.execute(
        "INSERT INTO webhook_queue(event_id, app, url, body, message_id, chat_jid, status, attempts, next_at, last_error, created_at, updated_at) "
        "VALUES('wh_deliv_1', 'demo', 'http://127.0.0.1:9/hook', NULL, 'm2', 'g@g.us', 'delivered', 1, ?, NULL, ?, ?)",
        (agora, agora, agora),
    )

    saude = hermes.coletar_saude(agora=agora)
    assert saude["wh_falhos"] == 0
    assert saude["wh_pendentes"] == 1
    slo = _slo_wh_falhos(saude)
    assert slo["valor"] == 0
    assert slo["ok"] is True
