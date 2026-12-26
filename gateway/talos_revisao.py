def deve_frear_por_swap(swap_alto: bool, freios_na_sequencia: int) -> str:
    if freios_na_sequencia < 0:
        raise ValueError("freios_na_sequencia negativo")
    if not swap_alto:
        return "nenhuma"
    if freios_na_sequencia == 0:
        return "frear"
    return "aguardar"
