"""O limite de swap do freio sobe conforme a necessidade (Felipe, 24/12/2026)."""
import pytest

from gateway import db, talos

AGORA = 1_000_000.0
MEM = {"nivel": 1, "nome": "x", "total_gb": 16.0, "livre_gb": 1.0, "swap_gb": 6.1, "wired_gb": 2.0}


@pytest.fixture(autouse=True)
def limpo():
    db.execute("DELETE FROM memoria_decisoes")
    db.kv_set(talos.CHAVE_LIMITE, None)


def corte(ha_s, regra="swap_alto", acao="frear"):
    talos.registrar("regra", regra, acao, "x", "x", MEM, AGORA - ha_s)


def test_dois_cortes_por_swap_sobem_o_limite_um_passo():
    corte(600)
    assert talos.ajustar_limite(AGORA, MEM) is None
    corte(300)
    assert talos.ajustar_limite(AGORA, MEM) == 6.25 and talos.limite_swap() == 6.25
    d = db.query("SELECT * FROM memoria_decisoes ORDER BY id")[-1]
    assert (d["quem"], d["acao"]) == ("limite", "ajustar_limite") and "6.0 -> 6.25" in d["porque"]


def test_espera_30_min_e_nunca_passa_de_6_5():
    corte(600), corte(300)
    talos.ajustar_limite(AGORA, MEM)
    corte(-60), corte(-120)
    assert talos.ajustar_limite(AGORA + 600, MEM) is None
    assert talos.ajustar_limite(AGORA + 1900, MEM) == 6.5
    corte(-2000), corte(-2100)
    assert talos.ajustar_limite(AGORA + 3900, MEM) is None and talos.limite_swap() == 6.5


@pytest.mark.parametrize("regra,swap", [("teto_swap", 6.1), ("livre_no_fim", 6.1), (None, 7.0)])
def test_aperto_de_verdade_devolve_ao_padrao(regra, swap):
    db.kv_set(talos.CHAVE_LIMITE, 6.5)
    corte(600), corte(300)
    if regra:
        corte(100, regra)
    assert talos.ajustar_limite(AGORA, dict(MEM, swap_gb=swap)) == 6.0


def test_seis_horas_sem_corte_voltam_ao_padrao():
    db.kv_set(talos.CHAVE_LIMITE, 6.5)
    corte(7 * 3600)
    assert talos.ajustar_limite(AGORA, MEM) == 6.0


def test_nao_sobe_um_limite_que_a_analise_baixou_sem_cortes():
    db.kv_set(talos.CHAVE_LIMITE, 5.5)
    assert talos.ajustar_limite(AGORA, MEM) is None and talos.limite_swap() == 5.5


def test_alerta_sem_acao_nao_conta_como_corte():
    corte(600, acao="nada"), corte(300, acao="nada")
    assert talos.ajustar_limite(AGORA, MEM) is None
