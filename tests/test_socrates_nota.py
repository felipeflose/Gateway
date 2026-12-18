"""O ciclo do Sócrates guarda a nota (quantos indicadores ele elogia): é o placar do Hércules."""
from gateway import db, socrates


def test_ciclo_guarda_a_nota():
    kpis = [{"kpi_nome": f"k{i}", "valor_atual": "1", "meta": "1", "veredito_obj": "BOM", "ok": True, "agente_id": "hestia"} for i in range(3)]
    foto = {"kpis": kpis, "bons": 3, "atencao": 0, "ruins": 0, "total_kpis": 3, "nota_kpis_pct": 100.0}
    r = socrates.rodar_ciclo(kpis_override=foto, usar_llm=False)
    assert r["ok"]
    nota = db.kv_get("socrates_nota", None)
    assert (nota["bons"], nota["total"]) == (3, 3) and nota["ts"] > 0
