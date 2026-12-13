"""Testes das 5 métricas oficiais DORA em gateway.sdlc_metricas."""
from gateway import db, sdlc_metricas

AGORA = 1_750_000_000.0


def test_metricas_dora_calcula_os_5_indicadores():
    eventos = [
        {"key": "KAN-1", "app": "falador", "status": "aplicado", "quando": AGORA - 3600, "lead_time_s": 120.0, "retrabalho": False, "recuperacao_s": None},
        {"key": "KAN-2", "app": "falador", "status": "falhou", "quando": AGORA - 1800, "lead_time_s": 60.0, "retrabalho": False, "recuperacao_s": None},
        {"key": "KAN-2", "app": "falador", "status": "aplicado", "quando": AGORA - 900, "lead_time_s": 180.0, "retrabalho": True, "recuperacao_s": 900.0},
        # Fora da janela de 7 dias: deve ser ignorado
        {"key": "KAN-OLD", "app": "falador", "status": "falhou", "quando": AGORA - 10 * 86400, "lead_time_s": 999.0, "retrabalho": False, "recuperacao_s": None},
    ]
    d = sdlc_metricas.metricas_dora(deploys=eventos, janela_dias=7, agora=AGORA)
    assert d["amostra"] == 3
    assert d["deployment_frequency"] == 2
    assert d["change_lead_time_s"] == 150.0
    assert d["failed_deployment_recovery_time_s"] == 900.0
    assert d["change_fail_rate_pct"] == 33.3
    assert d["deployment_rework_rate_pct"] == 50.0


def test_dora_aparece_no_prometheus_e_no_dashboard():
    db.kv_set("sdlc_deploys", [
        {"key": "KAN-1", "app": "falador", "status": "aplicado", "quando": 9_999_999_999.0, "lead_time_s": 42.0, "retrabalho": False, "recuperacao_s": None},
    ])
    prom = sdlc_metricas.exportar_prometheus()
    for nome in (
        "sdlc_dora_deployment_frequency",
        "sdlc_dora_change_lead_time_s",
        "sdlc_dora_failed_deployment_recovery_time_s",
        "sdlc_dora_change_fail_rate_pct",
        "sdlc_dora_deployment_rework_rate_pct",
    ):
        assert nome in prom
    html = sdlc_metricas.html_dashboard()
    assert "Métricas DORA" in html and "Deployment Rework Rate" in html


def test_dora_exposto_no_v1_sdlc_e_no_panel_html():
    from pathlib import Path
    from fastapi.testclient import TestClient
    from gateway import main

    cl = TestClient(main.app)
    r = cl.get("/v1/sdlc")
    assert r.status_code == 200
    body = r.json()
    assert "dora" in body and "dora_30d" in body
    for chave in (
        "deployment_frequency",
        "change_lead_time_s",
        "failed_deployment_recovery_time_s",
        "change_fail_rate_pct",
        "deployment_rework_rate_pct",
    ):
        assert chave in body["dora"]

    panel = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()
    for txt in (
        "function doraBloco(",
        "1. Deployment Frequency",
        "2. Change Lead Time",
        "3. Recovery Time (MTTR)",
        "4. Change Fail Rate",
        "5. Deployment Rework Rate",
    ):
        assert txt in panel
