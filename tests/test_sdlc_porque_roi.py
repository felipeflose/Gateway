import json

from gateway import db, sdlc_agora, sdlc_painel, sdlc_parte


def test_metricas_tem_o_roi():
    partes = [
        {"parte": 1, "ok": False, "modelo": "m", "segundos": 600, "spec": "a", "copiado": True},
        {"parte": 1, "ok": True, "modelo": "m", "segundos": 120, "spec": "b", "copiado": True},
        {"parte": 2, "ok": True, "modelo": "m", "segundos": 180, "spec": "c", "copiado": False},
        {"parte": 3, "ok": True, "modelo": "m", "segundos": 0, "spec": "d"},
    ]
    r = sdlc_painel._metricas([], partes)["roi"]
    assert {k: r[k] for k in ("minutos_modelo", "minutos_em_falha", "pct_tempo_em_falha",
                              "partes_copiadas", "partes_do_modelo")} == {
        "minutos_modelo": 15.0, "minutos_em_falha": 10.0, "pct_tempo_em_falha": 67,
        "partes_copiadas": 1, "partes_do_modelo": 2}
    assert r["partes_do_modelo_pct"] == 67 and r["minutos_por_card_aprovado"] is None
    assert sdlc_painel._metricas([], [])["roi"]["pct_tempo_em_falha"] is None
