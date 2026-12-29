import json
import subprocess
import time

from gateway import jano

from .test_jano_entregar import git, mundo  # noqa: F401


def test_suite_que_estoura_o_tempo_nao_reprova(mundo, monkeypatch):  # noqa: F811
    prod, _, estado = mundo
    antes = git(prod, "rev-parse", "HEAD")
    voltas = [set()]

    def testes(*a, **k):
        if voltas:
            return voltas.pop()
        raise subprocess.TimeoutExpired("pytest", 1500)

    monkeypatch.setattr(jano, "testes", testes)
    r = jano.entregar("card")
    assert r["status"] == "hades" and "TimeoutExpired" in r["motivo"]
    assert git(prod, "rev-parse", "HEAD") == antes and estado["reinicios"] == 0


def test_espera_no_hades_e_volta_para_a_fila(tmp_path, monkeypatch):
    monkeypatch.setattr(jano, "PROD", tmp_path)
    jano._para_hades("claude/x", "", "caiu sem motivo")
    jano._voltar_do_hades()
    assert not list((jano._pasta() / "fila").glob("*.json"))
    jano._voltar_do_hades(time.time() + jano.HADES_S + 1)
    arq, = (jano._pasta() / "fila").glob("*.json")
    assert json.loads(arq.read_text())["ramo"] == "claude/x"
