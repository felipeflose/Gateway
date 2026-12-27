"""Turnos do Mac (Felipe, 24/12/2026): das 06:30 às 18:30 é dia; das 18:30 às 06:30 roda tudo."""
from datetime import datetime

import pytest

from gateway import turnos


def em(h, m):
    return datetime(2026, 12, 24, h, m).timestamp()


@pytest.mark.parametrize("h,m,dia", [(6, 29, False), (6, 30, True), (12, 0, True), (18, 29, True),
                                     (18, 30, False), (23, 59, False), (0, 0, False)])
def test_de_dia(h, m, dia):
    assert turnos.de_dia(em(h, m)) is dia


def test_de_dia_o_investigador_passa_na_frente_da_esteira():
    meio_dia = em(12, 0)
    assert turnos.prioridade("investigador", "investigador", 4, meio_dia) == 2
    assert turnos.prioridade("investigador", "investigador", 3, meio_dia) == 2
    assert turnos.prioridade("admin", "sdlc", 1, meio_dia) == 3
    assert turnos.prioridade("admin", "sdlc", 4, meio_dia) == 4


def test_de_dia_o_urgente_e_os_outros_nao_mudam():
    meio_dia = em(12, 0)
    assert turnos.prioridade("investigador", "investigador", 0, meio_dia) == 0
    assert turnos.prioridade("investigador", "investigador", 1, meio_dia) == 1
    assert turnos.prioridade("falador", "videos", 3, meio_dia) == 3


def test_de_noite_nada_muda():
    noite = em(23, 0)
    assert turnos.prioridade("investigador", "investigador", 4, noite) == 4
    assert turnos.prioridade("admin", "sdlc", 1, noite) == 1


def test_um_card_por_janela_de_dia():
    assert turnos.CARDS_DE_DIA == 1


@pytest.mark.parametrize("dia_mes,h,m,dia", [(25, 12, 0, True), (26, 0, 1, False), (26, 12, 0, False), (27, 12, 0, False),
                                             (28, 6, 29, False), (28, 6, 30, True)])
def test_fim_de_semana_roda_tudo(dia_mes, h, m, dia):
    assert turnos.de_dia(datetime(2026, 12, dia_mes, h, m).timestamp()) is dia
