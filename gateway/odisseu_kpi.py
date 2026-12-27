"""KPI de nota média pós-auditoria do Odisseu."""

import math


def calcular_kpi_nota_media(notas: list, meta: float = 85.0) -> dict:
    """Calcula a nota média pós-auditoria e indica se está dentro da meta."""
    meta_float = float(meta)
    validas = [
        float(nota)
        for nota in (notas or [])
        if isinstance(nota, (int, float))
        and not isinstance(nota, bool)
        and math.isfinite(nota)
    ]
    amostra = len(validas)
    if amostra == 0:
        return {
            "media": None,
            "amostra": 0,
            "meta": meta_float,
            "dentro_da_meta": False,
        }

    media = round(sum(validas) / amostra, 1)
    return {
        "media": media,
        "amostra": amostra,
        "meta": meta_float,
        "dentro_da_meta": media >= meta_float,
    }
