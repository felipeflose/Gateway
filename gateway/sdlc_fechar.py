def fechar(resposta):
    ls = resposta.split("\n")
    saida = []
    dentro = False
    viu_igual = False
    viu_setas = False

    for l in ls:
        if l.startswith("=== EDITAR "):
            dentro = True
            viu_igual = False
            viu_setas = False
        elif dentro and l == "====":
            viu_igual = True
        elif dentro and l == ">>>>":
            viu_setas = True
        elif l == "=== fim ===":
            if dentro and viu_igual and not viu_setas:
                saida.append(">>>>")
            dentro = False
        saida.append(l)

    return "\n".join(saida)
