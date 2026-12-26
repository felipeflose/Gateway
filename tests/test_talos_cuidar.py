"""O que o Talos faz além do freio, e como o guardião chama."""
import pytest

from gateway import db, macmem, main, pegada, talos, talos_apps, talos_calor, talos_cura

MEM = {"nivel": 1, "nome": "x", "total_gb": 16.0, "livre_gb": 2.2, "swap_gb": 8.0, "wired_gb": 2.0}


def test_guardiao_desligado_nao_mexe_em_nada(monkeypatch):
    monkeypatch.setattr(macmem, "ativo", lambda: False)
    for mod, nome in ((talos_apps, "ajustar"), (talos_calor, "ajustar"), (pegada, "vigiar"), (talos_cura, "curar")):
        monkeypatch.setattr(mod, nome, lambda *a: pytest.fail("não podia rodar"))
    talos.cuidar("fila", 1.0, MEM, None)


def test_um_passo_que_falha_nao_para_os_outros(monkeypatch):
    monkeypatch.setattr(macmem, "ativo", lambda: True)
    feitos = []
    monkeypatch.setattr(talos_apps, "ajustar", lambda *a: 1 / 0)
    monkeypatch.setattr(pegada, "vigiar", lambda *a: feitos.append("medida"))
    monkeypatch.setattr(talos_cura, "curar", lambda *a: feitos.append("cura"))
    talos.cuidar("fila", 1.0, MEM, None)
    assert feitos == ["medida", "cura"]


def test_swap_parado_so_freia_com_pouca_memoria_livre():
    assert talos.avaliar(MEM, 0.0, 6.0) is None
    assert talos.avaliar(dict(MEM, livre_gb=1.8), 0.0, 6.0)[0] == "swap_alto"
    assert talos.avaliar(MEM, 0.6, 6.0)[0] == "swap_alto"           # subindo continua agindo como antes


def test_o_mesmo_aperto_conta_uma_vez():
    talos.zerar()
    assert [talos.aperto_novo(t) for t in (1000.0, 1010.0, 1100.0, 1219.0, 1400.0)] == [True, False, False, False, True]


class Fila:
    _active = None

    def frear(self, teto=False):
        return None

    def aliviar_memoria(self):
        return 0


def test_sem_modelo_para_soltar_desliga_apps(monkeypatch):
    monkeypatch.setattr(macmem, "ativo", lambda: True)
    monkeypatch.setattr(talos_apps, "liberar", lambda donos, q: ["investigador"])
    assert talos._aliviar(Fila())[:2] == ("desligar_apps", "não havia modelo para soltar: desliguei investigador")
    monkeypatch.setattr(talos_apps, "liberar", lambda donos, q: [])
    assert talos._aliviar(Fila())[0] == "nada"


class Parar(BaseException):
    pass


def test_o_guardiao_chama_cuidar_com_a_fila_e_o_aviso(monkeypatch):
    chamadas = []
    monkeypatch.setattr(main.whatsapp, "notify_admin", lambda *x, **k: True)
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: dict(MEM, swap_gb=0.0))
    monkeypatch.setattr(talos, "olhar", lambda *a: False)
    monkeypatch.setattr(talos, "cuidar", lambda q, agora, mem, avisar: chamadas.append((q, avisar)))
    monkeypatch.setattr(main, "_q", lambda: "fila")

    def parar(_s):
        raise Parar

    monkeypatch.setattr(main.time, "sleep", parar)
    with pytest.raises(Parar):
        main._mem_loop()
    assert chamadas == [("fila", main.whatsapp.notify_admin)]
