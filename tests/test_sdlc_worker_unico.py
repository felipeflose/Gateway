from gateway import sdlc_agente


class FioFalso:
    criados = []

    def __init__(self, target=None, name=None, daemon=None):
        self.name = name
        self.vivo = False
        FioFalso.criados.append(self)

    def start(self):
        self.vivo = True

    def is_alive(self):
        return self.vivo


def test_worker_so_liga_uma_vez(monkeypatch):
    FioFalso.criados = []
    monkeypatch.setenv("GATEWAY_SDLC", "1")
    monkeypatch.setattr(sdlc_agente.threading, "Thread", FioFalso)
    monkeypatch.setattr(sdlc_agente, "_worker", None)
    a = sdlc_agente.start_worker()
    b = sdlc_agente.start_worker()           # o FastAPI 0.165 roda o startup do router 2 vezes
    assert a is b and len(FioFalso.criados) == 1 and a.name == "sdlc-agente"


def test_religa_se_o_fio_morreu(monkeypatch):
    FioFalso.criados = []
    monkeypatch.setenv("GATEWAY_SDLC", "1")
    monkeypatch.setattr(sdlc_agente.threading, "Thread", FioFalso)
    monkeypatch.setattr(sdlc_agente, "_worker", None)
    a = sdlc_agente.start_worker()
    a.vivo = False
    b = sdlc_agente.start_worker()
    assert b is not a and len(FioFalso.criados) == 2


def test_desligado_nao_liga(monkeypatch):
    monkeypatch.setenv("GATEWAY_SDLC", "0")
    monkeypatch.setattr(sdlc_agente, "_worker", None)
    assert sdlc_agente.start_worker() is None
