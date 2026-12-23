from fastapi.testclient import TestClient

from gateway import config, main, relacoes


def test_rota_pede_admin_e_entrega_o_mapa():
    c = TestClient(main.app)
    assert c.get("/v1/admin/relacoes").status_code == 401
    d = c.get("/v1/admin/relacoes", headers={"Authorization": "Bearer " + config.env("ADMIN_TOKEN")}).json()
    assert d["agentes"] == relacoes.agentes() and d["mapa"] == relacoes.mapa()


def test_painel_tem_a_aba_relacoes():
    c = TestClient(main.app)
    html = c.get("/").text
    assert '["relacoes","🔗 Relações"]' in html and "/static/relacoes_painel.js" in html
    assert "relacoes:v=>window.VIEW_RELACOES(v)" in html
    assert "VIEW_RELACOES" in c.get("/static/relacoes_painel.js").text
