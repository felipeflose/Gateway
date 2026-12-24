"""Memória real de cada processo (com o que foi para o swap). 23/12/2026: o fseventsd passou de 8 GB e, por RSS, parecia ter 36 MB."""
import pytest

from gateway import pegada

TOPO = """Processes: 490 total, 5 running
2026/12/23 17:39:01
PhysMem: 15G used (2391M wired, 7433M compressor), 341M unused.

PID    MEM    COMMAND
85574  2025M  Code Helper (Plu
1036   8362M+ fseventsd
500    11G    llama-server
40543  3936K- pequeno
"""


@pytest.fixture(autouse=True)
def limpo():
    pegada._estado["t"] = 0.0


def test_le_o_top_do_maior_para_o_menor():
    r = pegada.pegadas(TOPO)
    assert r == [(500, "llama-server", 11.0), (1036, "fseventsd", 8.17), (85574, "Code Helper (Plu", 1.98), (40543, "pequeno", 0.0)]


def test_frase_diz_o_culpado_e_pula_o_modelo_de_ia():
    f = pegada.frase(TOPO)
    assert f == ("🗿 Talos: fseventsd (PID 1036) está ocupando 8.2 GB de memória, contando o que foi para o swap. "
                 "Nada foi fechado.")
    assert pegada.frase("1 9G ollama\n2 9G llama-server\n") is None


def test_abaixo_do_limite_nao_ha_culpado():
    assert pegada.frase("1036 3900M fseventsd\n") is None
    assert pegada.frase("") is None
    assert "1.0 GB" in pegada.frase("7 1024M x\n", limite_gb=1.0)


def test_vigiar_avisa_o_culpado():
    avisos = []
    r = pegada.vigiar(1000.0, lambda texto, **k: avisos.append((texto, k)), rodar=lambda: TOPO)
    assert r == pegada.frase(TOPO)
    assert avisos == [(r, {"key": "pegada_culpado", "min_interval_s": 21600})]


def test_vigiar_sem_culpado_nao_avisa():
    avisos = []
    assert pegada.vigiar(1000.0, lambda *a, **k: avisos.append(a), rodar=lambda: "1 10M x\n") is None
    assert avisos == []


def test_vigiar_mede_no_maximo_a_cada_5_minutos():
    medidas = []

    def rodar():
        medidas.append(1)
        return ""

    for agora in (1000.0, 1010.0, 1299.0, 1300.0):
        pegada.vigiar(agora, lambda *a, **k: None, rodar=rodar)
    assert len(medidas) == 2


def test_vigiar_nao_quebra_se_o_top_falhar():
    def rodar():
        raise OSError("sem top")

    assert pegada.vigiar(1000.0, lambda *a, **k: None, rodar=rodar) is None


def test_sem_rodar_usa_o_top(monkeypatch):
    chamadas = []

    class R:
        stdout = TOPO

    monkeypatch.setattr(pegada.subprocess, "run", lambda cmd, **k: chamadas.append(cmd) or R())
    assert pegada.vigiar(1000.0, lambda *a, **k: None) == pegada.frase(TOPO)
    assert chamadas == [["top", "-l", "1", "-o", "mem", "-n", "5", "-stats", "pid,mem,command"]]
