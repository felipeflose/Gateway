"""O Talos desliga apps para caber um modelo pesado e religa depois (decisão do Felipe, 23/12/2026)."""
import threading

import pytest

from gateway import db, talos_apps

LIGADOS = ["com.flose.obsidian-flask", "com.flose.openmetadata", "sh.brew.opensearch", "sh.brew.postgresql@16",
           "com.flose.falador-watchdog", "com.flose.falador-autoheal", "com.flose.falador", "com.flose.gateway"]


class Tarefa:
    def __lt__(self, outra):
        return False

    def __init__(self, app="admin", precisa=11.0, model=""):
        self.app, self.model = app, model
        self.meta = {} if precisa is None else {"precisa_gb": precisa}


class Fila:
    GRANDE_GB = 5.0

    def __init__(self, *espera, ativa=None):
        self._lock, self._heap, self._active = threading.Lock(), list(espera), ativa
        self.cancelados = []

    def cancel_app(self, app):
        self.cancelados.append(app)


MEM = {"nivel": 2, "nome": "x", "total_gb": 16.0, "livre_gb": 2.0, "swap_gb": 3.0, "wired_gb": 3.0}


@pytest.fixture(autouse=True)
def mac(monkeypatch):
    db.kv_set(talos_apps.CHAVE, None)
    db.kv_set(talos_apps.PAUSADO, None)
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



def servicos(monkeypatch, *extras):
    monkeypatch.setattr(talos_apps.procs, "launchd_jobs",
                        lambda: [{"label": x, "loaded": True, "pid": 1} for x in LIGADOS]
                        + [{"label": x, "loaded": True, "pid": pid} for x, pid in extras])


def test_qualquer_servico_fora_da_base_cai_e_a_base_nunca(mac, monkeypatch):
    base = [(x, 1) for x in ("com.flose.gateway-whatsapp", "com.flose.gateway-jano", "com.flose.panteao-n2",
                             "com.flose.mac-acordado", "sh.brew.ollama", "com.openssh.ssh-agent",
                             "com.microsoft.VSCode.ShipIt")]
    servicos(monkeypatch, ("com.flose.esteira-demos", 7), ("com.flose.relatorio-diario", None), *base)
    assert "esteira-demos" in talos_apps.liberar()
    assert "com.flose.esteira-demos" in mac["stop"]
    assert not {x for x, _ in base} & set(mac["stop"])
    assert "com.flose.gateway" not in mac["stop"] and "sh.brew.postgresql@16" not in mac["stop"]
    assert "com.flose.relatorio-diario" not in mac["stop"]          # agendado parado: não gasta memória


def test_app_ligado_depois_cai_enquanto_ha_modelo_pesado(mac, monkeypatch):
    roda(mac, Fila(Tarefa()), 1000.0)
    mac["stop"].clear()
    servicos(monkeypatch, ("com.flose.pululas", 9))
    assert roda(mac, Fila(ativa=Tarefa()), 1010.0) == "desligou"
    assert "com.flose.pululas" in mac["stop"] and "com.flose.pululas" in db.kv_get(talos_apps.CHAVE)["labels"]


def test_pedidos_do_app_derrubado_saem_da_fila_e_os_do_poupado_ficam(mac):
    q = Fila(Tarefa(app="falador"), ativa=Tarefa(app="admin"))
    roda(mac, q, 1000.0)
    assert "com.flose.falador" in mac["stop"] and "falador" in q.cancelados and "admin" not in q.cancelados


def test_so_o_dono_do_pedido_que_roda_e_poupado(mac):
    q = Fila(Tarefa(app="investigador"), ativa=Tarefa(app="falador"))
    roda(mac, q, 1000.0)
    assert "com.flose.falador" not in mac["stop"] and "falador" not in q.cancelados
