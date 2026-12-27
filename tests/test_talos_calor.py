"""Proteção térmica do Talos: respiro >= 86 °C, fecha Ollama >= 94 °C (2 min) e religa <= 76 °C (2 min) ou teto de 15 min."""
import pytest

from gateway import db, talos_calor, zeus_porta

MEM = {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": 4.0, "swap_gb": 2.0, "wired_gb": 2.0}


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


def test_pico_isolado_e_faixa_normal_m4_nao_fecham_ollama():
    q = FilaFake()
    # 88–90 °C é operação normal do M4 sob carga local: não fecha o Ollama
    assert talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 89.0) is None
    assert talos_calor.ajustar(q, 1200.0, MEM, ler_temp=lambda: 90.0) is None
    assert talos_calor.temp_recente() == 90.0
    assert not talos_calor.ativo()
    # Pico >= 94 °C que esfria antes de 2 min também não fecha
    assert talos_calor.ajustar(q, 1300.0, MEM, ler_temp=lambda: 95.0) is None
    assert talos_calor.ajustar(q, 1360.0, MEM, ler_temp=lambda: 96.0) is None
    assert talos_calor.ajustar(q, 1400.0, MEM, ler_temp=lambda: 88.0) is None
    assert talos_calor.ajustar(q, 1500.0, MEM, ler_temp=lambda: 95.0) is None
    assert not talos_calor.ativo()
    assert q.acoes == []


def test_calor_sem_ollama_ativo_nao_trava_a_fila():
    q = FilaFake(ollama_online=False)
    assert talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 96.0) is None
    assert talos_calor.ajustar(q, 1200.0, MEM, ler_temp=lambda: 97.0) is None
    assert not talos_calor.ativo()
    assert q.acoes == []


def test_calor_sustentado_fecha_ollama_e_frio_sustentado_religa():
    q = FilaFake()
    # 2 min >= 94 °C
    assert talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 94.0) is None
    assert talos_calor.ajustar(q, 1060.0, MEM, ler_temp=lambda: 95.5) is None
    assert talos_calor.ajustar(q, 1120.0, MEM, ler_temp=lambda: 94.5) == "fechou_ollama"
    assert talos_calor.ativo()
    assert q.acoes == [("frear", True), ("aliviar",), ("pause", True)]

    # 80 °C ainda não é frio o suficiente (alvo = 76 °C)
    assert talos_calor.ajustar(q, 1300.0, MEM, ler_temp=lambda: 80.0) is None
    assert talos_calor.ativo()

    # Cai para <= 76 °C (com swap <= 4.5, livre >= 2 e pressão normal), precisa segurar 2 min (120 s)
    assert talos_calor.ajustar(q, 1400.0, MEM, ler_temp=lambda: 76.0) is None
    assert talos_calor.ajustar(q, 1460.0, MEM, ler_temp=lambda: 73.0) is None
    assert talos_calor.ativo()

    # Sobe para 79 °C -> zera cronômetro de resfriamento
    assert talos_calor.ajustar(q, 1500.0, MEM, ler_temp=lambda: 79.0) is None
    assert talos_calor.ajustar(q, 1550.0, MEM, ler_temp=lambda: 72.0) is None
    assert talos_calor.ajustar(q, 1620.0, MEM, ler_temp=lambda: 71.0) is None
    assert talos_calor.ativo()

    # 120 s depois de 1550.0 -> religa Ollama
    assert talos_calor.ajustar(q, 1670.0, MEM, ler_temp=lambda: 70.0) == "religou_ollama"
    assert not talos_calor.ativo()
    assert ("resume", True) in q.acoes


@pytest.mark.parametrize("campo,valor_ruim", [
    ("swap_gb", 5.0),     # swap ainda alto (> 4,5 GB)
    ("livre_gb", 1.5),    # memória livre ainda baixa (< 2,0 GB)
    ("nivel", 2),         # pressão em aviso (> 1)
])
def test_nao_religa_antes_do_teto_enquanto_memoria_ou_swap_nao_normalizar(campo, valor_ruim):
    q = FilaFake()
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 900.0, "temp_c": 65.0, "frio_desde": 1000.0, "fechou_ollama": True})
    mem_ruim = {**MEM, campo: valor_ruim}

    # Antes do teto de 15 min, condição ruim zera frio_desde e mantém modo calor
    assert talos_calor.ajustar(q, 1300.0, mem_ruim, ler_temp=lambda: 65.0) is None
    assert talos_calor.ativo()
    assert talos_calor.estado()["frio_desde"] is None

    # Quando normaliza, precisa segurar 2 min inteiros antes de religar
    assert talos_calor.ajustar(q, 1400.0, MEM, ler_temp=lambda: 65.0) is None
    assert talos_calor.ajustar(q, 1519.0, MEM, ler_temp=lambda: 65.0) is None
    assert talos_calor.ativo()
    assert talos_calor.ajustar(q, 1520.0, MEM, ler_temp=lambda: 65.0) == "religou_ollama"
    assert not talos_calor.ativo()


def test_teto_de_15_min_nao_deixa_fila_parada_por_horas():
    q = FilaFake(ollama_online=False)
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 1000.0, "temp_c": 80.0, "frio_desde": None, "fechou_ollama": True})
    mem_aviso = {"nivel": 2, "nome": "aviso", "total_gb": 16.0, "livre_gb": 3.5, "swap_gb": 4.2, "wired_gb": 2.0}
    # Antes de 15 min com 80 °C e aviso: continua aguardando
    assert talos_calor.ajustar(q, 1800.0, mem_aviso, ler_temp=lambda: 80.0) is None
    assert talos_calor.ativo()
    # Aos 15 min (1000 + 900) ainda >= 85 °C: não religa quente
    assert talos_calor.ajustar(q, 1900.0, mem_aviso, ler_temp=lambda: 87.0) is None
    assert talos_calor.ativo()
    # Aos 15 min com chip < 85 °C e memória fora de crítico: destrava a fila
    assert talos_calor.ajustar(q, 1960.0, mem_aviso, ler_temp=lambda: 80.0) == "religou_ollama"
    assert not talos_calor.ativo()
    assert ("resume", True) in q.acoes


def test_memoria_incompleta_nao_religa():
    q = FilaFake()
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 60.0, "frio_desde": 1000.0, "fechou_ollama": True})
    assert talos_calor.ajustar(q, 3000.0, {}, ler_temp=lambda: 60.0) is None
    assert talos_calor.ativo()


def test_religa_ollama_mesmo_apos_reinicio_do_gateway():
    q = FilaFake(ollama_online=False)
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 60.0, "frio_desde": 1000.0, "fechou_ollama": True})
    assert talos_calor.ajustar(q, 1200.0, MEM, ler_temp=lambda: 60.0) == "religou_ollama"
    assert ("resume", True) in q.acoes
    assert not talos_calor.ativo()


def test_apos_reinicio_em_modo_calor_reforca_fechamento_do_ollama():
    q = FilaFake(ollama_online=True)
    q._paused = False
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 95.0, "frio_desde": None, "fechou_ollama": True})
    assert talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 95.0) is None
    assert ("pause", True) in q.acoes
    assert not q.ollama_up()
    q.acoes.clear()
    q._ollama_online = True
    assert talos_calor.ajustar(q, 1030.0, MEM, ler_temp=lambda: 95.0) is None
    assert q.acoes == []
    assert talos_calor.ajustar(q, 1065.0, MEM, ler_temp=lambda: 95.0) is None
    assert ("pause", True) in q.acoes


def test_limites_atuais_calibrados_para_m4():
    st = talos_calor.estado()
    assert st["entrar_c"] == 94.0
    assert st["sair_c"] == 76.0
    assert st["swap_sair_gb"] == 4.5
    assert st["livre_sair_gb"] == 2.0
    assert st["nivel_sair_max"] == 1
    assert st["max_pausa_s"] == 900.0

    # Mesmo com leitura antiga de 43.3 °C no histórico, sair_c fica em 76 °C
    db.execute("INSERT INTO memoria_leituras(ts, nivel, livre_gb, wired_gb, swap_gb, programas, temp_c) VALUES(1000, 1, 7.0, 2.0, 2.0, '{}', 43.3)")
    assert talos_calor.min_registrada() == 43.3
    assert talos_calor.temp_sair_c() == 76.0

    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 60.0, "sair_c": 45.3, "fechou_ollama": True})
    st_ativo = talos_calor.estado()
    assert st_ativo["sair_c"] == 76.0 and st_ativo["menor_temp_c"] == 43.3


def test_zeus_negado_bloqueia_fechar_ollama(monkeypatch):
    monkeypatch.setattr(zeus_porta, "pode", lambda *a, **k: False)
    q = FilaFake()
    talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 96.0)
    assert talos_calor.ajustar(q, 1200.0, MEM, ler_temp=lambda: 96.0) is None
    assert not talos_calor.ativo()
    assert q.acoes == []


def test_pausado_restaura_ollama_e_nao_ativa():
    q = FilaFake()
    talos_calor.ajustar(q, 1000.0, MEM, ler_temp=lambda: 96.0)
    assert talos_calor.ajustar(q, 1120.0, MEM, ler_temp=lambda: 96.0) == "fechou_ollama"
    db.kv_set(talos_calor.PAUSADO, True)
    assert talos_calor.ajustar(q, 1200.0, MEM, ler_temp=lambda: 97.0) == "pausado_restaurado"
    assert not talos_calor.ativo()
    assert talos_calor.ajustar(q, 1500.0, MEM, ler_temp=lambda: 97.0) is None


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


def test_falha_ao_religar_ollama_mantem_modo_calor_para_tentar_de_novo():
    class FilaFalhaPrimeira(FilaFake):
        def __init__(self):
            super().__init__(ollama_online=False)
            self._paused = True
            self._ollama_closed = True
            self.tentativas = 0

        def resume(self):
            self.tentativas += 1
            self.acoes.append(("resume", self._ollama_closed))
            if self.tentativas == 1:
                # Simula falha em _start_ollama(): fila continua pausada e _ollama_closed=True
                return
            self._ollama_closed = False
            self._paused = False
            self._ollama_online = True

    q = FilaFalhaPrimeira()
    db.kv_set(talos_calor.CHAVE, {"ativo": True, "desde": 500.0, "temp_c": 60.0, "frio_desde": 1000.0, "fechou_ollama": True})
    assert talos_calor.ajustar(q, 1200.0, MEM, ler_temp=lambda: 60.0) == "falhou_religar_ollama"
    assert talos_calor.ativo()  # NÃO apaga a chave: garante nova tentativa!
    assert talos_calor.ajustar(q, 1260.0, MEM, ler_temp=lambda: 60.0) == "religou_ollama"
    assert not talos_calor.ativo()
    assert q.tentativas == 2


def test_start_ollama_faz_fallback_para_ollama_serve(monkeypatch):
    from gateway import ai_queue

    q = ai_queue.AIQueue.__new__(ai_queue.AIQueue)
    q._ollama_closed = True
    up_estado = {"vivo": False}
    chamados = {"open": 0, "serve": 0}

    monkeypatch.setattr(ai_queue.time, "sleep", lambda _s: None)
    monkeypatch.setattr(q, "ollama_up", lambda: up_estado["vivo"])
    monkeypatch.setattr(
        ai_queue.subprocess, "run",
        lambda cmd, **kw: chamados.__setitem__("open", chamados["open"] + 1),
    )

    def fake_popen(cmd, **kw):
        chamados["serve"] += 1
        up_estado["vivo"] = True
        return None

    monkeypatch.setattr(ai_queue.subprocess, "Popen", fake_popen)
    import shutil
    monkeypatch.setattr(shutil, "which", lambda _n: "/opt/homebrew/bin/ollama")

    q._start_ollama()
    assert chamados["open"] == 1
    assert chamados["serve"] == 1
    assert q._ollama_closed is False
