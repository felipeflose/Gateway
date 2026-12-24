"""
Arquivo novo que recebe as linhas de um processo e devolve 5 indicadores com cor.
"""

from statistics import mean, pstdev
D = 86400.0
MIN = 5

def ind(id, nome, valor, unidade, minimo=None, maximo=None):
    if valor is None:
        return {"id": id, "nome": nome, "valor": None, "unidade": unidade, "minimo": minimo, "maximo": maximo, "cor": "cinza"}
    valor = round(float(valor), 2)
    cor = "vermelho" if (minimo is not None and valor < minimo) or (maximo is not None and valor > maximo) else "verde"
    return {"id": id, "nome": nome, "valor": valor, "unidade": unidade, "minimo": minimo, "maximo": maximo, "cor": cor}

def semana(linhas, agora, atras=0):
    return [x for x in linhas if atras * 7 * D <= agora - x["inicio"] < (atras + 1) * 7 * D]

def por_dia(linhas, agora):
    dias = [0] * 15
    for x in linhas:
        i = int((agora - x["inicio"]) // D)
        if 0 <= i < 15:
            dias[i] += 1
    return dias

def taxa(linhas):
    fim = [x for x in linhas if x["situacao"] in ["ok", "ruim"]]
    if len(fim) < MIN:
        return None
    return 100.0 * sum(1 for x in fim if x["situacao"] == "ok") / len(fim)

def comuns(linhas, agora, menos_e_bom=False):
    dias = por_dia(linhas, agora)
    media = mean(dias[1:])
    ritmo = desvio = None
    if media >= 1:
        ritmo = dias[0] / media
        sobra = dias[0] - media
        desvio = (max(sobra, 0.0) if menos_e_bom else abs(sobra)) / max(pstdev(dias[1:]), 1.0)
    atual = taxa(semana(linhas, agora))
    passada = taxa(semana(linhas, agora, 1))
    tendencia = None if atual is None or passada is None else atual - passada
    alvos = [x["alvo"] for x in linhas if x["situacao"] in ["ok", "ruim"] and x["alvo"] is not None]
    repeticao = 100.0 * (len(alvos) - len(set(alvos))) / len(alvos) if len(alvos) >= MIN else None
    return [
        ind("ritmo", "Ritmo do dia contra a média de 14 dias", ritmo, "x", None if menos_e_bom else 0.3, 3.0),
        ind("controle", "Desvio do limite de controle", desvio, "sigma", None, 3.0),
        ind("acerto", "Acerto em 7 dias", atual, "%", 90.0),
        ind("tendencia", "Variação do acerto na semana", tendencia, "pontos", -5.0),
        ind("repeticao", "Volta do mesmo alvo em 7 dias", repeticao, "%", None, 30.0)
    ]
