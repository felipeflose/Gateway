from fastapi.testclient import TestClient
from gateway import main, db


def test_estado_da_esteira_sem_login():
    db.kv_set("sdlc_execucoes", [{"key": "KAN-7", "status": "aplicado", "voltas": 1, "motivo": ""}])
    r = TestClient(main.app).get("/v1/sdlc")
    assert r.status_code == 200 and r.json()["execucoes"][0]["key"] == "KAN-7" and r.json()["tarefas"] == []


def test_aplicar_continua_pedindo_admin():
    assert TestClient(main.app).post("/v1/admin/sdlc/KAN-7/aplicar").status_code == 401
