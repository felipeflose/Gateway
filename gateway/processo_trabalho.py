"""Métricas de processo com começo e fim: vazão, fila parada, idade e tempo."""

from math import ceil
from statistics import median

from .processo_comuns import MIN, ind, semana

H = 3600.0


def trabalho(linhas, agora, limite_h=24.0):
    s7 = semana(linhas, agora)
    abertos = [x for x in linhas if x["situacao"] == "aberto"]
    fechados = [x for x in s7 if x["situacao"] != "aberto"]
    vazao = 100.0 * len(fechados) / len(s7) if len(s7) >= MIN else None
    estoque = len(abertos) / (len(s7) / 7.0) if s7 else None
    idade = max([(agora - x["inicio"]) / H for x in abertos], default=0.0) if linhas else None
    tempos = sorted((x["fim"] - x["inicio"]) / H for x in fechados if x["fim"] is not None and x["fim"] >= x["inicio"])
    meio = p95 = None
    if len(tempos) >= MIN:
        meio = median(tempos)
        p95 = tempos[ceil(0.95 * len(tempos)) - 1]
    return [
        ind("vazao", "Saída sobre entrada em 7 dias", vazao, "%", 90.0),
        ind("estoque", "Dias de trabalho parado na fila", estoque, "dias", None, 2.0),
        ind("idade", "Idade do item mais velho em aberto", idade, "h", None, 4 * limite_h),
        ind("mediana", "Tempo de ponta a ponta (mediana)", meio, "h", None, limite_h),
        ind("p95", "Tempo de ponta a ponta (95%)", p95, "h", None, 4 * limite_h),
    ]
