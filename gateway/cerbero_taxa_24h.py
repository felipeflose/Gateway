"""Cálculo puro da Taxa de Sucesso 24h do Cérbero e verificação da meta."""


def taxa_sucesso_24h(ok: int, falhas: int) -> float:
    """Calcula ok / (ok + falhas) em percentual com 1 casa decimal."""
    if ok < 0 or falhas < 0:
        raise ValueError("ok e falhas não podem ser negativos")
    total = ok + falhas
    if total == 0:
        return 0.0
    return round((ok / total) * 100.0, 1)


def dentro_da_meta(taxa: float, meta: float = 85.0) -> bool:
    """Retorna True se a taxa atingir ou superar a meta."""
    if taxa < 0 or meta < 0:
        raise ValueError("taxa e meta não podem ser negativas")
    return bool(taxa >= meta)
