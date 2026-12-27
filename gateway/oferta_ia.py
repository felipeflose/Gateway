"""Oferta de IA: decide se há modelo instalado aprovado para uma função."""

NOTA_BOA = 75.0


def decidir(funcao, provas, instalados):
    """Diz se há modelo instalado com prova aprovada para ``funcao``."""
    armas = [m for m in instalados if "embed" not in m.lower() and "whisper" not in m.lower()]
    feitas = sorted(
        (p for p in provas if p["funcao"] == funcao and p["model"] in armas),
        key=lambda x: (-float(x["nota_pct"]), float(x["latencia_s"])),
    )

    if feitas and float(feitas[0]["nota_pct"]) >= NOTA_BOA:
        melhor = feitas[0]
        nota = float(melhor["nota_pct"])
        return {
            "situacao": "tem",
            "model": melhor["model"],
            "nota": nota,
            "motivo": f"{melhor['model']} fez {nota}% em {funcao}",
        }

    provados = {x["model"] for x in feitas}
    faltam = [m for m in armas if m not in provados]
    if not armas or faltam:
        detalhe = ", ".join(faltam) if faltam else "nenhum modelo instalado"
        return {
            "situacao": "em_prova",
            "model": None,
            "nota": None,
            "motivo": f"faltam provas de {funcao}: {detalhe}",
        }

    detalhes = "; ".join(f"{x['model']} fez {float(x['nota_pct'])}%" for x in feitas)
    return {
        "situacao": "nao_tem",
        "model": None,
        "nota": None,
        "motivo": f"nenhuma IA instalada chegou a {int(NOTA_BOA)}% em {funcao}: {detalhes}",
    }
