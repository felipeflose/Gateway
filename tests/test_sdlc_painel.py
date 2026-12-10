from fastapi.testclient import TestClient
from gateway import main, db

ADMIN = {"Authorization": "Bearer admin-test"}


def test_sdlc_status_lista_tarefas_da_esteira():
    cl = TestClient(main.app)
    assert cl.get("/v1/admin/sdlc").status_code == 401
    r = cl.get("/v1/admin/sdlc", headers=ADMIN)
    assert r.status_code == 200 and r.json()["tarefas"] == [] and r.json()["execucoes"] == []
    db.kv_set("sdlc_execucoes", [{"key": "KAN-9", "status": "aprovado", "voltas": 1, "motivo": ""}])
    assert cl.get("/v1/admin/sdlc", headers=ADMIN).json()["execucoes"][0]["key"] == "KAN-9"


def test_pagina_da_esteira_existe():
    r = TestClient(main.app).get("/static/esteira.html")
    assert r.status_code == 200 and "Esteira SDLC" in r.text and "/v1/admin/sdlc" in r.text
