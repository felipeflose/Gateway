"""Linhas de cards concluídos (LLM local × agy) no gráfico de temperatura 24 h do Talos."""
from fastapi.testclient import TestClient

from gateway import db, macmem, main, talos as qv

AGORA = 1_800_000_000.0


def test_cards_24h_separa_concluidos_local_e_agy_no_dossie(monkeypatch):
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": 5.0, "swap_gb": 1.0, "wired_gb": 2.0})
    h1 = int((AGORA - 3600) // 3600) * 3600
    h2 = int(AGORA // 3600) * 3600
    db.kv_set("sdlc_execucoes", [
        {"key": "KAN-1", "status": "aprovado", "modelo": "qwen2.5-coder:7b", "inicio": h1 + 60, "fim": h1 + 600},
        {"key": "KAN-2", "status": "aplicado", "modelo": "agy/gemini-4-neon-medium", "inicio": h1 + 100, "fim": h1 + 700},
        {"key": "KAN-3", "status": "aprovado", "modelo": "agy/claude-sonnet", "inicio": h2 + 10, "fim": h2 + 200},
        {"key": "KAN-4", "status": "falhou", "modelo": "qwen2.5-coder:14b", "inicio": h2 + 20, "fim": h2 + 300},
        {"key": "KAN-5", "status": "aprovado", "modelo": "qwen3:8b", "inicio": AGORA - 30 * 3600, "fim": AGORA - 29 * 3600},
    ])
    serie = qv.cards_24h(AGORA)
    assert len(serie) == 24
    por_h = {int(x["hora"]): x for x in serie}
    assert por_h[h1]["local"] == 1 and por_h[h1]["agy"] == 1
    assert por_h[h2]["local"] == 0 and por_h[h2]["agy"] == 1
    assert sum(x["local"] for x in serie) == 1 and sum(x["agy"] for x in serie) == 2
    d = qv.dossie(AGORA)
    assert "cards_24h" in d and len(d["cards_24h"]) == 24


def test_painel_talos_desenha_linhas_cards_local_e_agy():
    c = TestClient(main.app)
    js = c.get("/static/talos_painel.js").text
    assert "cards_24h" in js and "Cards LLM local" in js and "Cards agy" in js
