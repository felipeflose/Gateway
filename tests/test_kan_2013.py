"""Testes do card KAN-2013: cálculo do KPI 'Disponibilidade Apps' em gateway/argos.py."""
from __future__ import annotations

from gateway import argos


def _slo_disp(av: dict) -> dict:
    return next(s for s in av["slos"] if s["id"] == "apps_disponiveis")


def test_todas_apps_monitoradas_online_retorna_100():
    apps = [
        {"name": "falador", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False},
        {"name": "investigador", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False},
        {"name": "obsidian-graph", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False},
        {"name": "gateway", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False},
    ]
    saude = argos.coletar_saude(apps_override=apps)
    assert saude["apps_monitoradas"] == 4
    assert saude["apps_online"] == 4
    assert saude["apps_paradas"] == []

    av = argos.slos_agente(saude)
    slo = _slo_disp(av)
    assert slo["nome"] == "Disponibilidade Apps"
    assert slo["valor"] == 100.0
    assert slo["meta"] == "= 100%"
    assert slo["ok"] is True
    assert slo["detalhe"] == "4/4 online"


def test_uma_app_parada_reflete_proporcao_real():
    apps = [
        {"name": "falador", "status": "active", "running": False, "processes": [{"running": False}], "intent_stop": False},
        {"name": "investigador", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False},
        {"name": "obsidian-graph", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False},
        {"name": "gateway", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False},
    ]
    saude = argos.coletar_saude(apps_override=apps)
    assert saude["apps_monitoradas"] == 4
    assert saude["apps_online"] == 3
    assert saude["apps_paradas"] == ["falador"]

    av = argos.slos_agente(saude)
    slo = _slo_disp(av)
    assert slo["valor"] == 75.0
    assert slo["ok"] is False
    assert "3/4 online" in slo["detalhe"]
    assert "falador" in slo["detalhe"]


def test_arredondamento_nao_mascara_falha_em_muitas_apps():
    # 1999/2000 = 99.95% -> round(..., 1) seria 100.0%, mascarando a falha
    saude = {
        "apps_monitoradas": 2000,
        "apps_online": 1999,
        "apps_paradas": ["falador"],
        "apps_bloqueadas": [],
        "procs_total": 2000,
        "procs_ok": 1999,
    }
    av = argos.slos_agente(saude)
    slo = _slo_disp(av)
    assert slo["valor"] < 100.0
    assert slo["valor"] == 99.9
    assert slo["ok"] is False


def test_app_inativa_ou_parada_intencionalmente_nao_reduz_disponibilidade():
    apps = [
        {"name": "falador", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False},
        {"name": "investigador", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False},
        {"name": "pausada", "status": "active", "running": False, "processes": [{"running": False}], "intent_stop": True},
        {"name": "bloqueada", "status": "blocked", "running": False, "processes": [{"running": False}], "intent_stop": False},
        {"name": "sem_proc", "status": "active", "running": None, "processes": [], "intent_stop": False},
    ]
    saude = argos.coletar_saude(apps_override=apps)
    assert saude["apps_monitoradas"] == 2
    assert saude["apps_online"] == 2
    assert saude["apps_paradas"] == []
    assert saude["apps_bloqueadas"] == ["bloqueada"]

    av = argos.slos_agente(saude)
    slo = _slo_disp(av)
    assert slo["valor"] == 100.0
    assert slo["ok"] is True


def test_lista_vazia_nao_causa_divisao_por_zero():
    saude = argos.coletar_saude(apps_override=[])
    assert saude["apps_monitoradas"] == 0
    assert saude["apps_online"] == 0
    assert saude["apps_paradas"] == []

    av = argos.slos_agente(saude)
    slo = _slo_disp(av)
    assert slo["valor"] == 100.0
    assert slo["ok"] is True

    # Dict vazio passado explicitamente também não deve falhar nem consultar apps reais
    av_vazio = argos.slos_agente({})
    slo_vazio = _slo_disp(av_vazio)
    assert slo_vazio["valor"] == 100.0
    assert slo_vazio["ok"] is True
