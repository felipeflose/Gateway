"""Testes do cálculo de prontidão dos cards do Odisseu."""
from __future__ import annotations

from gateway.odisseu_prontidao import calcular_prontidao, meta_prontidao_atingida


def test_calcular_prontidao_exemplos():
    assert calcular_prontidao(193, 130) == 67.4
    assert calcular_prontidao(0, 0) == 0.0


def test_calcular_prontidao_total_zero_ou_negativo():
    assert calcular_prontidao(0, 10) == 0.0
    assert calcular_prontidao(-5, 3) == 0.0
    assert calcular_prontidao(-1, -1) == 0.0


def test_calcular_prontidao_prontos_maior_que_total_limita_em_100():
    assert calcular_prontidao(10, 10) == 100.0
    assert calcular_prontidao(10, 15) == 100.0


def test_calcular_prontidao_prontos_zero_ou_negativo():
    assert calcular_prontidao(100, 0) == 0.0
    assert calcular_prontidao(100, -3) == 0.0


def test_meta_prontidao_atingida():
    assert meta_prontidao_atingida(67.4) is False
    assert meta_prontidao_atingida(79.9) is False
    assert meta_prontidao_atingida(80.0) is True
    assert meta_prontidao_atingida(95.2) is True
    assert meta_prontidao_atingida(75.0, meta=75.0) is True
    assert meta_prontidao_atingida(74.9, meta=75.0) is False
