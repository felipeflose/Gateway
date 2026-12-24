from fastapi.testclient import TestClient

from gateway import ambiente
from gateway.main import app


def test_qa_recusa_o_que_age_no_mac_e_a_prod_nao(monkeypatch):
    cl = TestClient(app)
    rotas = ["/v1/procs/stop-all", "/v1/procs/kill/1", "/v1/procs/jobs/x/stop", "/v1/jira/issues",
             "/v1/admin/disco/varrer", "/v1/admin/cerbero/liberar-ram", "/v1/admin/panteao/hestia/rodar"]
    monkeypatch.setenv("GATEWAY_AMBIENTE", "qa")
    for rota in rotas:
        r = cl.post(rota)
        assert r.status_code == 403 and "QA não age" in r.json()["error"], rota
    assert cl.get("/health").status_code == 200
    monkeypatch.setenv("GATEWAY_AMBIENTE", "prod")
    for rota in rotas[-2:]:
        assert cl.post(rota).status_code != 403, rota          # sem token: 401, mas não é a trava


def test_leitura_e_dados_do_proprio_qa_seguem_livres():
    assert not ambiente.mexe_na_maquina("GET", "/v1/procs/jobs")
    assert not ambiente.mexe_na_maquina("POST", "/v1/admin/atlas/delegacoes/1")
