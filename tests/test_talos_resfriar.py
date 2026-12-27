"""Talos esfria o Mac pelo software: quente, a tarefa de fundo espera (Felipe, 24/12/2026)."""
import pytest

from gateway import db, talos_resfriar as r

AGORA = 1_800_000_000.0


@pytest.fixture(autouse=True)
def limpo():
    r.zerar()


def leitura(temp, seg_atras=10):
    db.execute("INSERT INTO memoria_leituras(ts, nivel, livre_gb, swap_gb, wired_gb, temp_c, programas) VALUES(?,?,?,?,?,?,?)",
               (AGORA - seg_atras, 1, 5.0, 1.0, 3.0, temp, "{}"))


def segurar(prioridade=4, esperou=30, agora=AGORA):
    return r.segurar(prioridade, agora - esperou, agora)


def test_quente_segura_o_fundo_e_deixa_o_urgente():
    leitura(90.0)
    assert segurar(4) is True and segurar(2) is True
    assert segurar(1) is False and segurar(0) is False and segurar(-1) is False


def test_morno_nao_comeca_a_segurar():
    leitura(80.0)
    assert segurar() is False


def test_so_solta_quando_esfria_ate_75():
    leitura(81.0, 30)
    assert segurar() is True
    leitura(78.0, 20)
    assert segurar() is True
    leitura(75.0, 10)
    assert segurar() is False
    leitura(78.0, 5)
    assert segurar() is False


def test_ninguem_espera_mais_de_10_minutos():
    leitura(95.0)
    assert segurar(esperou=599) is True
    assert segurar(esperou=600) is False


def test_sem_leitura_ou_leitura_velha_nao_trava_a_fila():
    assert segurar() is False
    leitura(95.0, 181)
    assert segurar() is False
    leitura(None, 5)
    assert segurar() is False
