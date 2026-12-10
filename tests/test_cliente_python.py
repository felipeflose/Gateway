"""Cliente Python do Gateway (clients/python/gateway_client.py): pede com wait:false e acompanha pelo id.
02/12/2026 (achado do Investigador): o prazo contava a espera na fila, e pedido P4 atrás do júri do Falador dava
"tempo esgotado" ainda na fila. Esperar na fila não conta; o prazo só corre depois que a tarefa começa a rodar."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "clients" / "python"))
import gateway_client  # noqa: E402


def test_espera_longa_na_fila_nao_estoura_o_prazo(monkeypatch):
    relogio = [1000.0]
    monkeypatch.setattr(time, "time", lambda: relogio[0])
    monkeypatch.setattr(time, "sleep", lambda s: relogio.__setitem__(0, relogio[0] + 60))   # cada espera: 1 min

    consultas = []

    def falso(method, path, body=None, timeout=None):
        if method == "POST":
            return {"ok": True, "task_id": "ai_x", "status": "queued"}
        consultas.append(path)
        n = len(consultas)
        if n < 30:                                           # 30 min na fila (prazo pedido: 10 s)
            return {"status": "queued"}
        if n < 32:
            return {"status": "running", "started_at": relogio[0]}
        return {"status": "completed", "response": "pronto"}

    gw = gateway_client.Gateway(token="t")
    monkeypatch.setattr(gw, "_call", falso)
    assert gw._ia("/v1/ai/generate", {"model": "m", "prompt": "p"}, timeout=10)["response"] == "pronto"


def test_rodando_alem_do_prazo_desiste(monkeypatch):
    relogio = [1000.0]
    monkeypatch.setattr(time, "time", lambda: relogio[0])
    monkeypatch.setattr(time, "sleep", lambda s: relogio.__setitem__(0, relogio[0] + 60))

    def falso(method, path, body=None, timeout=None):
        if method == "POST":
            return {"ok": True, "task_id": "ai_y", "status": "queued"}
        return {"status": "running", "started_at": 1000.0}

    gw = gateway_client.Gateway(token="t")
    monkeypatch.setattr(gw, "_call", falso)
    try:
        gw._ia("/v1/ai/generate", {"model": "m", "prompt": "p"}, timeout=10)
        assert False, "devia desistir"
    except gateway_client.GatewayError as e:
        assert "ai_y" in str(e)


def test_reserva_modelo_pelo_cliente(monkeypatch):
    """Investigador, 03/12/2026: o laço escreve → sandbox → corrige baixava o coder 8 vezes."""
    import importlib, sys
    from fastapi.testclient import TestClient
    from gateway import main, disco, registry
    c = TestClient(main.app)
    sys.path.insert(0, "clients/python")
    gwc = importlib.import_module("gateway_client")
    gw = gwc.Gateway.__new__(gwc.Gateway)
    gw.url, gw.timeout = "", 10

    class S:
        def request(self, method, url, json=None, timeout=None):
            return c.request(method, url, json=json, headers={"Authorization": "Bearer " + main.config.env("ADMIN_TOKEN")})
    gw.s = S()
    with gw.reserva_modelo("qwen2.5-coder:7b", "teste", ttl_s=60):
        assert "qwen2.5-coder:7b" in disco.reservados()
    assert "qwen2.5-coder:7b" not in disco.reservados()
