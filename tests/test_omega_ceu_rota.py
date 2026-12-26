"""A rota do céu do Ω guarda o que já viu."""
from gateway import db, omega, panteao_painel


def test_rota_devolve_e_guarda(monkeypatch):
    falso = {"omega_pct": 80.0, "calculado_em": 1.0, "pilares": [], "ranking": [
        {"id": "zeus", "nome": "Zeus", "pilar": "p", "nota_pct": 1.0, "peso_exato_pct": 100.0, "dimensoes": [],
         "metricas": [{"codigo": "Z-V-a", "dimensao": "D", "nome": "n", "valor": "1", "meta": "1", "ok": True,
                       "pontos": 1.0, "peso_global_pct": 1.0, "ganho_max_omega_pct": 0.0}]}]}
    pedidos = []
    monkeypatch.setattr(omega, "calcular_omega", lambda **k: pedidos.append(k) or falso)
    d = panteao_painel.omega_ceu_dados("admin")
    assert d["ranking"][0]["metricas"][0]["nova"] is True
    assert db.kv_get("omega_ceu_vistas") == {"codigos": ["Z-V-a"], "novas": ["Z-V-a"]}
    assert pedidos == [{"persistir": False, "incluir_detalhe_metricas": True}]
    assert "/v1/admin/omega/ceu" in [r.path for r in panteao_painel.router.routes]
    assert "/v1/admin/omega" in [r.path for r in panteao_painel.router.routes]
