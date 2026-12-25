import runpy
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "reiniciar_ocioso.py"
IA = ["tarefa de IA rodando", "12 tarefa(s) de IA na fila"]


def carregar():
    return runpy.run_path(str(SCRIPT))


@pytest.mark.parametrize("motivos,esperou,pode", [
    ([], 0, True), (IA, 9999, False), (IA[1:], 119, False), (IA[1:], 120, True),
    (["trabalho em andamento: esteira"], 9999, False),
    (IA + ["pedido de cards no Jira em andamento"], 9999, False),
    (["reserva de memória ativa"], 9999, False),
])
def test_pode_reiniciar(motivos, esperou, pode):
    assert carregar()["pode_reiniciar"]({"ocioso": not motivos, "motivos": motivos}, esperou) is pode


def test_main_reinicia_com_fila_sempre_cheia():
    g = carregar()["main"].__globals__
    relogio, chamadas = [1000.0], []

    def sleep(s):
        relogio[0] += s

    def get(url, **kw):
        motivos = IA[1:] if pausas else IA          # pausada, a que roda termina e sobra só a fila
        return SimpleNamespace(status_code=200, text="ok", json=lambda: {"ocioso": False, "motivos": motivos})

    pausas = []

    g["time"] = SimpleNamespace(time=lambda: relogio[0], sleep=sleep, strftime=lambda f: "00:00:00")
    g["requests"] = SimpleNamespace(get=get, post=lambda url, **k: pausas.append(url))
    g["subprocess"] = SimpleNamespace(run=lambda *a, **k: chamadas.append(a[0]))
    assert g["main"](7200) == 0
    assert chamadas and chamadas[0][:2] == ["launchctl", "kickstart"]
    assert pausas == [g["BASE"] + "/v1/ai/admin/pause"] and relogio[0] - 1000 < 200
