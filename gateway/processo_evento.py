"""
Module to process events and calculate metrics.
"""

from collections import Counter
from .processo_comuns import MIN, ind, por_dia, semana

H = 3600.0

def evento(linhas, agora):
    if not linhas:
        return [
            ind("sequencia", "Falhas seguidas agora", None, "falhas", None, 3),
            ind("parados", "Dias sem atividade na semana", None, "dias", None, 2),
            ind("silencio", "Maior silêncio em 7 dias", None, "h", None, 48.0),
            ind("concentracao", "Peso do alvo que mais aparece", None, "%", None, 50.0),
            ind("ultimo_ok", "Tempo desde o último acerto", None, "h", None, 48.0)
        ]

    fim = sorted([x for x in linhas if x["situacao"] in ("ok", "ruim")], key=lambda x: -x["inicio"])
    acertos = [x["inicio"] for x in fim if x["situacao"] == "ok"]

    sequencia = None
    if fim:
        sequencia = len([x for x in fim if not acertos or x["inicio"] > acertos[0]])

    parados = por_dia(linhas, agora)[:7].count(0) if linhas else None

    s7 = semana(linhas, agora)
    silencio = peso = None
    if len(s7) >= MIN:
        horas = sorted(x["inicio"] for x in s7) + [agora]
        silencio = max(b - a for a, b in zip(horas, horas[1:])) / H

    alvos = [x["alvo"] for x in s7 if x["alvo"]]
    if len(alvos) >= MIN:
        peso = 100.0 * Counter(alvos).most_common(1)[0][1] / len(alvos)

    ultimo = (agora - acertos[0]) / H if acertos else None

    return [
        ind("sequencia", "Falhas seguidas agora", sequencia, "falhas", None, 3),
        ind("parados", "Dias sem atividade na semana", parados, "dias", None, 2),
        ind("silencio", "Maior silêncio em 7 dias", silencio, "h", None, 48.0),
        ind("concentracao", "Peso do alvo que mais aparece", peso, "%", None, 50.0),
        ind("ultimo_ok", "Tempo desde o último acerto", ultimo, "h", None, 48.0)
    ]
