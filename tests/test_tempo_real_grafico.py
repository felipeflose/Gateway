"""Testes do gráfico unificado em tempo real (Raio-X Ao Vivo) no backend e no painel."""

from __future__ import annotations

import time
from pathlib import Path

from gateway import db, tempo_real


def test_serie_ao_vivo_agrega_temperatura_ia_cards_e_erros():
    agora = time.time()
    # 1. Leituras do Mac
    db.execute(
        "INSERT INTO memoria_leituras(ts, livre_gb, swap_gb, wired_gb, nivel, temp_c, programas) VALUES(?, ?, ?, ?, ?, ?, ?)",
        (agora - 300, 6.4, 2.5, 3.1, 1, 78.5, "{}"),
    )
    db.execute(
        "INSERT INTO memoria_leituras(ts, livre_gb, swap_gb, wired_gb, nivel, temp_c, programas) VALUES(?, ?, ?, ?, ?, ?, ?)",
        (agora - 60, 7.2, 2.1, 3.0, 0, 56.0, "{}"),
    )
    # 2. Tarefas IA
    db.garantir_modelo("qwen2.5-coder:7b")
    db.execute(
        "INSERT INTO ai_tasks(task_id, app, category, model, status, created_at, started_at, finished_at) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
        ("t-ok", "gateway", "sdlc", "qwen2.5-coder:7b", "completed", agora - 180, agora - 170, agora - 120),
    )
    db.execute(
        "INSERT INTO ai_tasks(task_id, app, category, model, status, created_at, started_at, finished_at) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
        ("t-fail", "gateway", "sdlc", "qwen2.5-coder:7b", "failed", agora - 150, agora - 140, agora - 130),
    )
    # 3. Cards SDLC
    db.kv_set("sdlc_execucoes", [
        {"key": "KAN-501", "app": "gateway", "status": "aprovado", "modelo": "agy/claude-sonnet-5-5-low",
         "inicio": agora - 100, "fim": agora - 40},
        {"key": "KAN-502", "app": "gateway", "status": "falhou", "modelo": "qwen2.5-coder:7b",
         "inicio": agora - 90, "fim": agora - 50},
    ])
    # 4. Erro de auditoria
    db.execute(
        "INSERT INTO audit_events(ts, module, app, action, target, status, error) VALUES(?, ?, ?, ?, ?, ?, ?)",
        (agora - 80, "sdlc", "gateway", "executar", "KAN-502", "erro", "teste falhou"),
    )

    g = tempo_real.serie_ao_vivo(
        janela_min=60,
        agora=agora,
        mem={"livre_gb": 7.2, "swap_gb": 2.1, "temp_c": 56.0},
        fila_info={"ativo": None, "na_fila": []},
        agentes_agora=[
            {"id": "talos", "etapa": "vigiando", "status": "ok"},
            {"id": "atlas", "etapa": "analisando", "status": "warn"},
        ],
    )
    assert g["janela_min"] == 60 and g["passo_min"] == 2
    assert len(g["pontos"]) == 30
    assert g["totais"]["ia_ok"] == 1 and g["totais"]["ia_falha"] == 1
    assert g["totais"]["cards_ok"] == 1 and g["totais"]["cards_falha"] == 1
    assert g["totais"]["erros"] == 1
    assert g["totais"]["temp_pico_c"] == 78.5
    assert g["totais"]["swap_pico_gb"] == 2.5
    assert g["fluxo"]["agentes"] == {"trabalhando": 1, "vigiando": 1, "alerta": 1, "total": 2}
    assert "última 1h" in g["resumo_narrativo"]


def test_serie_ao_vivo_suporta_janelas_6h_e_24h():
    g6 = tempo_real.serie_ao_vivo(janela_min=360)
    g24 = tempo_real.serie_ao_vivo(janela_min=1440)
    assert g6["janela_min"] == 360 and g6["passo_min"] == 15 and len(g6["pontos"]) == 24
    assert g24["janela_min"] == 1440 and g24["passo_min"] == 60 and len(g24["pontos"]) == 24


def test_painel_aovivo_contem_grafico_explicativo():
    html = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()
    for txt in (
        "graficoAoVivo(d.grafico_ao_vivo)",
        "function graficoAoVivo(g)",
        "Raio-X Ao Vivo",
        "Talos fecha Ollama",
        "Meta fria p/ religar",
        "janela_min=",
    ):
        assert txt in html
