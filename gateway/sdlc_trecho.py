def achar(base, antigo):
    if antigo.strip() == "":
        return None
    linhas = base.splitlines(keepends=True)
    alvo = antigo.splitlines()
    for k in range(len(linhas) - len(alvo) + 1):
        if [l.rstrip("\n") for l in linhas[k:k + len(alvo)]] == alvo:
            inicio = len("".join(linhas[:k]))
            fim = len("".join(linhas[:k + len(alvo)]))
            return (inicio, fim)
        if [l.strip() for l in linhas[k:k + len(alvo)]] == [l.strip() for l in alvo]:
            inicio = len("".join(linhas[:k]))
            fim = len("".join(linhas[:k + len(alvo)]))
            return (inicio, fim)
    return None

def consertar(resposta):
    ls = resposta.splitlines()
    saida = []
    i = 0
    while i < len(ls):
        if ls[i].startswith("=== EDITAR "):
            j = i + 1
            while j < len(ls) and ls[j] != "=== fim ===":
                j += 1
            bloco = ls[i + 1:j]
            setas = [k for k, l in enumerate(bloco) if l.strip() == ">>>>"]
            tem_igual = any(l.strip() == "====" for l in bloco)
            if "<<<<" in bloco and not tem_igual and len(setas) == 1 and j < len(ls):
                bloco[setas[0]] = "===="
                bloco.append(">>>>")
            saida += [ls[i]] + bloco
            i = j
        else:
            saida.append(ls[i])
            i += 1
    return "\n".join(saida) + ("\n" if resposta.endswith("\n") else "")
