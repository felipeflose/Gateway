"""Frases provocadoras do Sócrates e histórico de indicadores fora da meta."""


def alfinetar(pergunta, alvo, dias):
    if dias >= 7:
        frase = f"Uma semana fora da meta: ou a meta é mentira, ou o cuidado de {alvo} é. Qual das duas?"
    elif dias >= 3:
        frase = f"Dias de promessa e nada: {alvo} sabe consertar ou só sabe prometer?"
    elif dias >= 1:
        frase = f"Ontem {alvo} já estava 'ajustando'. O que mudou desde ontem?"
    else:
        frase = "Olimpo, você diz que cuida de tudo. Então prove."
    return f"{frase} {pergunta}"


def desde_quando(antes, fora, agora):
    antes = antes or {}
    return {k: antes.get(k, agora) for k in fora}
