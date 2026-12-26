"""Proteção térmica do Talos: fecha Ollama >= 85 °C (2 min) e religa só com Mac frio e folgado (5 min)."""
import pytest

from gateway import db, talos_calor, zeus_porta

MEM = {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": 7.0, "swap_gb": 2.0, "wired_gb": 2.0}


class FilaFake:
    def __init__(self, *, ollama_online=True):
        self.acoes = []
        self._ollama_closed = False
        self._ollama_online = ollama_online

    def frear(self, teto=False):
        self.acoes.append(("frear", teto))
        return "t1"

    def aliviar_memoria(self):
        self.acoes.append(("aliviar",))
        return 1

    def pause(self, close_ollama=False):
        self.acoes.append(("pause", close_ollama))
        if close_ollama:
            self._ollama_closed = True
            self._ollama_online = False

    def resume(self):
        self.acoes.append(("resume", self._ollama_closed))
        self._ollama_closed = False
        self._ollama_online = True

    def ollama_up(self):
        return self._ollama_online


@pytest.fixture(autouse=True)
def _limpo(monkeypatch):
    talos_calor.zerar()
    db.kv_set(talos_calor.CHAVE, None)
    db.kv_set(talos_calor.CHAVE_MIN, None)
    db.kv_set(talos_calor.PAUSADO, None)
    db.execute("DELETE FROM memoria_leituras")
    monkeypatch.setattr(zeus_porta, "pode", lambda *a, **k: True)
    yield
    talos_calor.zerar()
    db.kv_set(talos_calor.CHAVE, None)
    db.kv_set(talos_calor.CHAVE_MIN, None)
    db.kv_set(talos_calor.PAUSADO, None)


def test_pico_isolado_nao_fecha_ollama():
    q = FilaFake()
    assert talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 88.0) is None
    assert talos_calor.ajustar(q, 1060.0, MEM, ler_temp=lambda: 89.0) is None   # só 1 min
    assert talos_calor.ajustar(q, 1100.0, MEM, ler_temp=lambda: 80.0) is None   # esfriou antes de 2 min
    assert talos_calor.ajustar(q, 1200.0, MEM, ler_temp=lambda: 88.0) is None   # cronômetro recomeçou
    assert not talos_calor.ativo()
    assert q.acoes == []


def test_calor_sustentado_fecha_ollama_e_frio_sustentado_religa():
    q = FilaFake()
    # 2 min >= 85 °C
    assert talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 85.0) is None
    assert talos_calor.ajustar(q, 1060.0, MEM, ler_temp=lambda: 87.5) is None
    assert talos_calor.ajustar(q, 1120.0, MEM, ler_temp=lambda: 86.0) == "fechou_ollama"
    assert talos_calor.ativo()
    assert q.acoes == [("frear", True), ("aliviar",), ("pause", True)]

    # Sem histórico prévio, menor registrada começa em 85 °C (fallback -> 45 °C quando registrada é 43 °C):
    # fixa menor registrada em 43.0 °C (alvo de saída = 45.0 °C)
    db.kv_set(talos_calor.CHAVE_MIN, 43.0)

    # 50 °C ainda não é frio o suficiente (alvo = 43.0 + 2.0 = 45.0 °C)
    assert talos_calor.ajustar(q, 1500.0, MEM, ler_temp=lambda: 50.0) is None
    assert talos_calor.ativo()

    # Cai para <= 45 °C (com swap <= 3, livre >= 6 e pressão normal), mas precisa segurar 5 min (300 s)
    assert talos_calor.ajustar(q, 2000.0, MEM, ler_temp=lambda: 45.0) is None
    assert talos_calor.ajustar(q, 2200.0, MEM, ler_temp=lambda: 44.0) is None
    assert talos_calor.ativo()

    # Sobe para 48 °C -> zera cronômetro de resfriamento
    assert talos_calor.ajustar(q, 2250.0, MEM, ler_temp=lambda: 48.0) is None
    assert talos_calor.ajustar(q, 2300.0, MEM, ler_temp=lambda: 44.0) is None
    assert talos_calor.ajustar(q, 2500.0, MEM, ler_temp=lambda: 43.5) is None
    assert talos_calor.ativo()

    # 300 s depois de 2300.0 -> religa Ollama
    assert talos_calor.ajustar(q, 2600.0, MEM, ler_temp=lambda: 43.0) == "religou_ollama"
    assert not talos_calor.ativo()
    assert ("resume", True) in q.acoes


@pytest.mark.parametrize("campo,valor_ruim", [
    ("swap_gb", 3.5),     # swap ainda alto (> 3,0 GB)
    ("livre_gb", 5.5),    # memória livre ainda baixa (< 6,0 GB)
    ("nivel", 2),         # pressão em aviso (> 1)
])
def test_nao_religa_enquanto_memoria_ou_swap_nao_normalizar(campo, valor_ruim):
    q = FilaFake()
    db.kv_set(talos_calor.CHAVE_MIN, 43.0)
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 44.0, "frio_desde": 1000.0, "fechou_ollama": True})
    mem_ruim = {**MEM, campo: valor_ruim}

    # Mesmo frio (<= 45 °C) e já passados 5 min, condição ruim zera frio_desde e mantém modo calor
    assert talos_calor.ajustar(q, 1400.0, mem_ruim, ler_temp=lambda: 44.0) is None
    assert talos_calor.ativo()
    assert talos_calor.estado()["frio_desde"] is None

    # Quando normaliza, precisa segurar mais 5 min inteiros antes de religar
    assert talos_calor.ajustar(q, 1500.0, MEM, ler_temp=lambda: 44.0) is None
    assert talos_calor.ajustar(q, 1799.0, MEM, ler_temp=lambda: 44.0) is None
    assert talos_calor.ativo()
    assert talos_calor.ajustar(q, 1800.0, MEM, ler_temp=lambda: 44.0) == "religou_ollama"
    assert not talos_calor.ativo()


def test_memoria_incompleta_nao_religa():
    q = FilaFake()
    db.kv_set(talos_calor.CHAVE_MIN, 43.0)
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 44.0, "frio_desde": 1000.0, "fechou_ollama": True})
    assert talos_calor.ajustar(q, 1500.0, {}, ler_temp=lambda: 44.0) is None
    assert talos_calor.ativo()


def test_religa_ollama_mesmo_apos_reinicio_do_gateway():
    # Simula Gateway reiniciado com modo calor salvo no banco e _ollama_closed=False na fila nova
    q = FilaFake(ollama_online=False)
    db.kv_set(talos_calor.CHAVE_MIN, 43.0)
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 44.0, "frio_desde": 1000.0, "fechou_ollama": True})
    assert talos_calor.ajustar(q, 1300.0, MEM, ler_temp=lambda: 44.0) == "religou_ollama"
    assert ("resume", True) in q.acoes
    assert not talos_calor.ativo()


def test_apos_reinicio_em_modo_calor_reforca_fechamento_do_ollama():
    # Simula Gateway reiniciado: modo calor ainda ativo no banco, mas fila voltou despausada e Ollama aberto
    q = FilaFake(ollama_online=True)
    q._paused = False
    db.kv_set(talos_calor.CHAVE_MIN, 43.0)
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 88.0, "frio_desde": None, "fechou_ollama": True})
    assert talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 88.0) is None
    assert ("pause", True) in q.acoes
    assert not q.ollama_up()
    # Cooldown de 60s evita spam de pause se outra chamada vier logo em seguida
    q.acoes.clear()
    q._ollama_online = True
    assert talos_calor.ajustar(q, 1030.0, MEM, ler_temp=lambda: 88.0) is None
    assert q.acoes == []
    # Depois de 60s, reforça de novo se Ollama ainda estiver vivo
    assert talos_calor.ajustar(q, 1065.0, MEM, ler_temp=lambda: 88.0) is None
    assert ("pause", True) in q.acoes


def test_menor_temperatura_registrada_so_desce_e_estado_sempre_atual():
    # Sem histórico: usa fallback de 45 °C
    st = talos_calor.estado()
    assert st["sair_c"] == 45.0
    assert st["swap_sair_gb"] == 3.0
    assert st["livre_sair_gb"] == 6.0
    assert st["nivel_sair_max"] == 1

    # Com leitura de 43.3 °C no histórico: alvo vira 45.3 °C
    db.execute("INSERT INTO memoria_leituras(ts, nivel, livre_gb, wired_gb, swap_gb, programas, temp_c) VALUES(1000, 1, 7.0, 2.0, 2.0, '{}', 43.3)")
    assert talos_calor.min_registrada() == 43.3
    assert talos_calor.temp_sair_c() == 45.3

    # Nova leitura mais baixa (40.5 °C) abaixa o piso para sempre (nunca sobe mesmo se ler 70 °C depois)
    assert talos_calor.min_registrada(40.5) == 40.5
    assert talos_calor.min_registrada(70.0) == 40.5
    assert talos_calor.temp_sair_c() == 42.5

    # Mesmo com kv antigo gravado com sair_c=65.0, estado() devolve sempre o alvo atual (42.5 °C)
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 60.0, "sair_c": 65.0, "fechou_ollama": True})
    st_ativo = talos_calor.estado()
    assert st_ativo["sair_c"] == 42.5 and st_ativo["menor_temp_c"] == 40.5


def test_zeus_negado_bloqueia_fechar_ollama(monkeypatch):
    monkeypatch.setattr(zeus_porta, "pode", lambda *a, **k: False)
    q = FilaFake()
    talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 90.0)
    assert talos_calor.ajustar(q, 1200.0, MEM, ler_temp=lambda: 90.0) is None
    assert not talos_calor.ativo()
    assert q.acoes == []


def test_pausado_restaura_ollama_e_nao_ativa():
    q = FilaFake()
    talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 89.0)
    assert talos_calor.ajustar(q, 1120.0, MEM, ler_temp=lambda: 89.0) == "fechou_ollama"
    db.kv_set(talos_calor.PAUSADO, True)
    assert talos_calor.ajustar(q, 1200.0, MEM, ler_temp=lambda: 92.0) == "pausado_restaurado"
    assert not talos_calor.ativo()
    assert talos_calor.ajustar(q, 1500.0, MEM, ler_temp=lambda: 92.0) is None


def test_sensor_ausente_e_intervalo_de_leitura():
    q = FilaFake()
    chamadas = []

    def sensor():
        chamadas.append(1)
        return None

    assert talos_calor.ajustar(q, 1000.0, MEM, ler_temp=sensor) is None
    assert talos_calor.ajustar(q, 1010.0, MEM, ler_temp=sensor) is None   # dentro de 30 s: reusa cache
    assert len(chamadas) == 1
    assert talos_calor.ajustar(q, 1031.0, MEM, ler_temp=sensor) is None   # passou 30 s: lê de novo
    assert len(chamadas) == 2
