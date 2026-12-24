"""O Talos reinicia o fseventsd inchado. 23/12/2026: ele passou de 10 GB e levou o swap a 12,9 GB."""
import pytest

from gateway import db, talos_cura

INCHADO = "1036   8362M  fseventsd\n85574  2025M  Code Helper (Plu\n"
COMANDO = ["sudo", "-n", "/usr/bin/killall", "fseventsd"]


class R:
    def __init__(self, returncode=0, stdout=""):
        self.returncode, self.stdout = returncode, stdout


def mem(swap=12.0):
    return {"nivel": 2, "nome": "x", "total_gb": 16.0, "livre_gb": 1.0, "swap_gb": swap, "wired_gb": 3.0}


class Mac:
    def __init__(self, topo=INCHADO, saida=0):
        self.topo, self.saida, self.comandos = topo, saida, []

    def __call__(self, cmd):
        self.comandos.append(cmd)
        return R(stdout=self.topo) if cmd[0] == "top" else R(self.saida)

    def reinicios(self):
        return [c for c in self.comandos if c[0] == "sudo"]


@pytest.fixture(autouse=True)
def limpo():
    talos_cura._estado.update(medida=0.0, cura=0.0)


def decisoes():
    return db.query("SELECT * FROM memoria_decisoes ORDER BY id")


def test_reinicia_o_fseventsd_inchado_e_registra_sem_mandar_whatsapp():
    mac, avisos = Mac(), []
    r = talos_cura.curar(10000.0, mem(), lambda t, **k: avisos.append((t, k)), rodar=mac)
    assert r == "fseventsd reiniciado"
    assert mac.comandos == [["top", "-l", "1", "-o", "mem", "-n", "5", "-stats", "pid,mem,command"], COMANDO]
    d = decisoes()[-1]
    assert (d["quem"], d["regra"], d["acao"]) == ("regra", "fseventsd_inchado", "reiniciar_fseventsd")
    assert d["porque"] == "fseventsd com 8.2 GB e swap em 12.0 GB"
    assert avisos == []


def test_sem_permissao_registra_que_nao_agiu():
    avisos = []
    r = talos_cura.curar(10000.0, mem(), lambda t, **k: avisos.append(t), rodar=Mac(saida=1))
    assert len(avisos) == 1 and "sem permissão" in avisos[0]
    assert r == "sem permissão para reiniciar o fseventsd"
    assert decisoes()[-1]["acao"] == "nada"


def test_com_swap_baixo_nem_mede():
    mac = Mac()
    assert talos_cura.curar(10000.0, mem(swap=3.9), lambda *a, **k: None, rodar=mac) is None
    assert mac.comandos == []


@pytest.mark.parametrize("topo", ["1036 3900M fseventsd\n", "85574 9G Code Helper (Plu\n", ""])
def test_so_reinicia_o_fseventsd_acima_de_4_gb(topo):
    mac = Mac(topo)
    assert talos_cura.curar(10000.0, mem(), lambda *a, **k: None, rodar=mac) is None
    assert mac.reinicios() == []


def test_mede_a_cada_5_minutos_e_reinicia_no_maximo_1_vez_por_hora():
    mac = Mac()
    for agora in (10000.0, 10010.0, 10300.0, 13599.0, 13900.0):
        talos_cura.curar(agora, mem(), lambda *a, **k: None, rodar=mac)
    assert len([c for c in mac.comandos if c[0] == "top"]) == 4
    assert len(mac.reinicios()) == 2


def test_erro_no_top_nao_quebra():
    def rodar(cmd):
        raise OSError("sem top")

    assert talos_cura.curar(10000.0, mem(), lambda *a, **k: None, rodar=rodar) is None


def test_sem_rodar_usa_o_subprocess(monkeypatch):
    mac = Mac()
    monkeypatch.setattr(talos_cura.subprocess, "run", lambda cmd, **k: mac(cmd))
    assert talos_cura.curar(10000.0, mem(), lambda *a, **k: None) == "fseventsd reiniciado"
    assert mac.reinicios() == [COMANDO]
