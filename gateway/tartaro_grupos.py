import re


def assinatura(motivo):
    texto = (motivo or "").lower()
    texto = re.sub(r"\S*\d\S*", "#", texto)
    texto = " ".join(texto.split())
    return texto[:120]


def agrupar(erros, agora):
    grupos = {}
    limite_24h = agora - 86400
    limite_7d = agora - 7 * 86400

    for erro in erros:
        categoria = erro["categoria_erro"]
        agente = erro["agente"]
        causa = assinatura(erro.get("motivo"))
        chave = (categoria, agente, causa)

        criado_em = erro["criado_em"]
        atualizado_em = erro["atualizado_em"]
        ocorrencias = erro["ocorrencias"]

        if chave not in grupos:
            grupos[chave] = {
                "categoria": categoria,
                "agente": agente,
                "causa": causa,
                "total_24h": 0,
                "total_7d": 0,
                "primeira": criado_em,
                "ultima": atualizado_em,
                "tem_delegacao": False,
            }

        grupo = grupos[chave]
        if atualizado_em >= limite_24h:
            grupo["total_24h"] += ocorrencias
        if atualizado_em >= limite_7d:
            grupo["total_7d"] += ocorrencias
        if criado_em < grupo["primeira"]:
            grupo["primeira"] = criado_em
        if atualizado_em > grupo["ultima"]:
            grupo["ultima"] = atualizado_em
        if erro.get("delegacao_id"):
            grupo["tem_delegacao"] = True

    return sorted(grupos.values(), key=lambda g: (-g["total_24h"], g["causa"]))
