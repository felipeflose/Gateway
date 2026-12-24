"""O Talos desliga apps para caber um modelo pesado e religa depois (decisão do Felipe, 23/12/2026)."""
import threading

import pytest

from gateway import db, talos_apps

LIGADOS = ["com.flose.obsidian-flask", "com.flose.openmetadata", "sh.brew.opensearch", "sh.brew.postgresql@16",
           "com.flose.falador-watchdog", "com.flose.falador-autoheal", "com.flose.falador", "com.flose.gateway"]


class Tarefa:
    def __init__(self, app="admin", precisa=11.0, model=""):
        self.app, self.model = app, model
        self.meta = {} if precisa is None else {"precisa_gb": precisa}


class Fila:
    GRANDE_GB = 5.0

    def __init__(self, *espera, ativa=None):
        self._lock, self._heap, self._active = threading.Lock(), list(espera), ativa


MEM = {"nivel": 2, "nome": "x", "total_gb": 16.0, "livre_gb": 2.0, "swap_gb": 3.0, "wired_gb": 3.0}


@pytest.fixture(autouse=True)
def mac(monkeypatch):
    db.kv_set(talos_apps.CHAVE, None)
    db.kv_set(talos_apps.PAUSADO, None)
    db.kv_set(talos_apps.MANTER, None)
    feito = {"stop": [], "start": []}
    monkeypatch.setattr(talos_apps.procs, "launchd_jobs",
                        lambda: [{"label": x, "loaded": True} for x in LIGADOS]
                        + [{"label": "com.flose.investigador", "loaded": False}])
    monkeypatch.setattr(talos_apps.procs, "job_stop", lambda x: feito["stop"].append(x) or {"ok": True})
    monkeypatch.setattr(talos_apps.procs, "job_start", lambda x: feito["start"].append(x) or {"ok": True})
    return feito


def roda(mac, q, agora, mem=MEM):
    return talos_apps.ajustar(q, agora, mem)


def test_modelo_pesado_sem_espaco_desliga_so_o_que_esta_ligado_e_nunca_o_banco(mac):
    assert roda(mac, Fila(Tarefa()), 1000.0) == "desligou"
    assert mac["stop"] == ["com.flose.falador-watchdog", "com.flose.falador-autoheal", "com.flose.obsidian-flask",
                           "com.flose.openmetadata", "sh.brew.opensearch", "com.flose.falador"]
    d = db.query("SELECT * FROM memoria_decisoes ORDER BY id")[-1]
    assert (d["regra"], d["acao"]) == ("modelo_pesado", "desligar_apps") and "falador" in d["porque"]


def test_nao_desliga_o_app_que_pediu_o_modelo_mas_os_vigias_caem(mac):
    roda(mac, Fila(Tarefa(app="falador")), 1000.0)
    assert mac["stop"] == ["com.flose.falador-watchdog", "com.flose.falador-autoheal", "com.flose.obsidian-flask",
                           "com.flose.openmetadata", "sh.brew.opensearch"]


@pytest.mark.parametrize("fila,livre", [
    (Fila(), 2.0),                           # sem tarefa
    (Fila(Tarefa(precisa=3.0)), 2.0),        # modelo pequeno
    (Fila(Tarefa(precisa=None)), 2.0),       # tamanho desconhecido
    (Fila(Tarefa(precisa=6.0)), 9.0),        # já cabe
])
def test_sem_necessidade_nao_desliga(mac, fila, livre):
    assert roda(mac, fila, 1000.0, dict(MEM, livre_gb=livre)) is None
    assert mac["stop"] == []


def test_fica_desligado_enquanto_o_pesado_roda_e_nao_desliga_de_novo(mac):
    roda(mac, Fila(Tarefa()), 1000.0)
    assert roda(mac, Fila(ativa=Tarefa()), 2000.0) is None
    assert mac["start"] == []


def test_religa_na_ordem_inversa_depois_de_5_minutos_sem_pesado(mac):
    roda(mac, Fila(Tarefa()), 1000.0)
    desligados = list(mac["stop"])
    assert roda(mac, Fila(), 1100.0) is None
    assert roda(mac, Fila(), 1399.0) is None
    assert roda(mac, Fila(), 1400.0) == "religou"
    assert mac["start"] == list(reversed(desligados))
    assert db.kv_get(talos_apps.CHAVE) is None


def test_outro_pesado_no_meio_zera_a_espera(mac):
    roda(mac, Fila(Tarefa()), 1000.0)
    roda(mac, Fila(), 1100.0)
    roda(mac, Fila(Tarefa()), 1300.0)
    assert roda(mac, Fila(), 1500.0) is None
    assert mac["start"] == []


def test_quem_reaparece_e_derrubado_de_novo(mac):
    roda(mac, Fila(Tarefa()), 1000.0)
    primeiro = list(mac["stop"])
    mac["stop"].clear()
    assert roda(mac, Fila(Tarefa()), 1010.0) is None      # o launchd falso continua listando todos como ligados
    assert mac["stop"] == primeiro


def test_nao_religa_enquanto_a_fila_tiver_modelo_pesado(mac):
    roda(mac, Fila(Tarefa()), 1000.0)
    assert roda(mac, Fila(Tarefa()), 50000.0) is None
    assert mac["start"] == []


def test_um_14b_rodando_sem_anotacao_tambem_segura_os_apps(mac):
    roda(mac, Fila(Tarefa()), 1000.0)
    rodando = Fila(ativa=Tarefa(precisa=None, model="qwen2.5-coder:14b"))
    assert roda(mac, rodando, 1100.0) is None and roda(mac, rodando, 9000.0) is None
    assert mac["start"] == []


def test_pausado_nao_desliga_e_religa_o_que_estava_desligado(mac):
    roda(mac, Fila(Tarefa()), 1000.0)
    db.kv_set(talos_apps.PAUSADO, True)
    assert roda(mac, Fila(Tarefa()), 1010.0) == "religou"
    mac["stop"].clear()
    assert roda(mac, Fila(Tarefa()), 1020.0) is None and mac["stop"] == []


def test_app_mantido_nao_cai_nem_com_modelo_pesado(mac):
    db.kv_set(talos_apps.MANTER, ["obsidian-graph", "infra-dados"])
    roda(mac, Fila(Tarefa()), 1000.0)
    assert mac["stop"] == ["com.flose.falador-watchdog", "com.flose.falador-autoheal", "com.flose.falador"]


def test_mantido_depois_de_desligado_volta_na_hora_e_o_resto_fica(mac):
    roda(mac, Fila(Tarefa()), 1000.0)
    db.kv_set(talos_apps.MANTER, ["obsidian-graph"])
    mac["stop"].clear()
    assert roda(mac, Fila(Tarefa()), 1010.0) is None
    assert mac["start"] == ["com.flose.obsidian-flask"]
    assert "com.flose.obsidian-flask" not in mac["stop"] and "com.flose.openmetadata" in mac["stop"]
    assert "com.flose.obsidian-flask" not in db.kv_get(talos_apps.CHAVE)["labels"]
