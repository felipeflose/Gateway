"""A arma leve do Prometeu: o melhor modelo pequeno nas provas. Fica no SSD para os agentes não esperarem memória."""
TETO_GB = 3.5
def arma_leve(placar, funcoes):
    melhor, nota_melhor = None, 0.0
    for p in placar:
        gb = float(p.get("size_gb") or 0)
        f = p.get("funcoes") or {}
        if not 0 < gb <= TETO_GB or p.get("aptidao") == "barrado" or any(x not in f for x in funcoes):
            continue
        nota = sum(float(f[x].get("nota_pct") or 0) for x in funcoes) / len(funcoes)
        if nota > nota_melhor:
            melhor, nota_melhor = p["model"], nota
    return melhor
def atual():
    from . import arena_prometeu
    return arma_leve(arena_prometeu._placar_unificado(), arena_prometeu.FUNCOES)
