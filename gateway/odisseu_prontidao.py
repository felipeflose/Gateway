"""Cálculo do percentual de prontidão dos cards do Odisseu e checagem da meta."""
from __future__ import annotations


def calcular_prontidao(total: int, prontos: int) -> float:
    """Devolve o percentual de cards prontos com 1 casa decimal (0.0 a 100.0)."""
    if total <= 0 or prontos <= 0:
        return 0.0
    if prontos >= total:
        return 100.0
    return round((prontos / total) * 100.0, 1)


def meta_prontidao_atingida(percentual: float, meta: float = 80.0) -> bool:
    """Devolve True se o percentual atingiu ou superou a meta."""
    return bool(percentual >= meta)
