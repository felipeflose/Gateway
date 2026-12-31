"""Botão "Desligar TUDO". Nada aqui chama o launchctl nem mata processo de verdade."""
import json

import pytest

from gateway import main, procs


@pytest.fixture
def mundo(monkeypatch, tmp_path):
    cmds, mortos = [], []
    jobs = [{"label": n, "plist": f"/p/{n}", "loaded": n != "com.flose.parado"}
            for n in ("com.flose.gateway", "sh.brew.postgresql@16", "com.google.a", "com.flose.parado",
                      "com.flose.falador-watchdog")]

    def run(cmd, timeout=10):
        cmds.append(cmd)
        return 0, "77" if cmd[0] == "pgrep" else ""

    manifesto = json.dumps({"processes": [{"label": "sh.brew.postgresql@16"}]})
    monkeypatch.delenv("GATEWAY_AMBIENTE", raising=False)
    monkeypatch.setattr(procs, "_run", run)
    monkeypatch.setattr(procs, "launchd_jobs", lambda: list(jobs))
    monkeypatch.setattr(procs, "processes", lambda: [{"pid": 88, "command": "python -m gateway.main"},
                                                     {"pid": 89, "command": "vim notas.txt"}])
    monkeypatch.setattr(procs, "kill_tree", lambda pid, **kw: mortos.append(pid))
    monkeypatch.setattr(procs.db, "query", lambda *a: [{"manifest": manifesto}])
    monkeypatch.setattr(procs.audit, "record", lambda *a, **kw: None)
    monkeypatch.setattr(procs.config, "DATA_DIR", tmp_path)
    return cmds, mortos, tmp_path


def _labels(cmds, acao):
    return [c[2].split("/")[-1] for c in cmds if c[:2] == ["launchctl", acao]]


def test_desliga_tudo_na_ordem_e_so_o_que_e_nosso(mundo):
    cmds, mortos, pasta = mundo
    assert procs.desligar_tudo()["ok"]
    assert _labels(cmds, "disable") == ["com.flose.falador-watchdog", "com.flose.parado", "sh.brew.postgresql@16",
                                        "com.flose.gateway"]
    assert _labels(cmds, "bootout") == ["com.flose.falador-watchdog", "sh.brew.postgresql@16", "com.flose.gateway"]
    assert cmds[-1][1] == "bootout" and cmds[-1][2].endswith("/com.flose.gateway")
    assert mortos == [77, 88]
    assert "com.flose.parado|/p/com.flose.parado|0" in (pasta / "desligado.txt").read_text()


def test_fora_da_prod_nao_faz_nada(mundo, monkeypatch):
    cmds, mortos, _ = mundo
    monkeypatch.setenv("GATEWAY_AMBIENTE", "qa")
    assert not procs.desligar_tudo()["ok"] and cmds == [] and mortos == []


def test_rota_responde_antes_de_desligar(monkeypatch):
    agendado = []

    class Timer:
        def __init__(self, segundos, f):
            agendado.append((segundos, f))

        def start(self):
            pass

    monkeypatch.setattr(main.threading, "Timer", Timer)
    assert main.procs_desligar_tudo("admin") == {"ok": True}
    assert agendado == [(2, procs.desligar_tudo)]


def test_painel_tem_o_botao():
    html = (procs.Path(__file__).resolve().parent.parent / "gateway" / "panel.html").read_text()
    assert "/v1/procs/desligar-tudo" in html and "Desligar TUDO" in html
