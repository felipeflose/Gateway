"""A arma leve do Prometeu: o melhor modelo pequeno nas provas (Felipe, 23/12/2026: agente esperando memória é culpa do Prometeu)."""
from gateway import prometeu_leve

FUNCOES = ("triagem", "codigo")


def modelo(nome, gb, triagem, codigo, **extra):
    return {"model": nome, "size_gb": gb, "funcoes": {"triagem": {"nota_pct": triagem}, "codigo": {"nota_pct": codigo}}, **extra}


def test_escolhe_o_melhor_entre_os_pequenos():
    placar = [modelo("fraco:1b", 1.0, 20, 20), modelo("bom:1.7b", 1.3, 80, 40), modelo("grande:14b", 9.0, 100, 100)]
    assert prometeu_leve.arma_leve(placar, FUNCOES) == "bom:1.7b"


def test_o_teto_e_3_5_gb():
    assert prometeu_leve.TETO_GB == 3.5
    assert prometeu_leve.arma_leve([modelo("a", 3.5, 50, 50), modelo("b", 3.6, 90, 90)], FUNCOES) == "a"


def test_quem_nao_fez_todas_as_provas_nao_entra():
    incompleto = {"model": "novo", "size_gb": 1.0, "funcoes": {"triagem": {"nota_pct": 100}}}
    assert prometeu_leve.arma_leve([incompleto, modelo("completo", 2.0, 40, 40)], FUNCOES) == "completo"


def test_barrado_e_sem_tamanho_nao_entram():
    placar = [modelo("barrado", 1.0, 90, 90, aptidao="barrado"), modelo("sem_tamanho", None, 90, 90)]
    assert prometeu_leve.arma_leve(placar, FUNCOES) is None


def test_atual_usa_o_placar_das_provas(monkeypatch):
    from gateway import arena_prometeu
    monkeypatch.setattr(arena_prometeu, "FUNCOES", FUNCOES)
    monkeypatch.setattr(arena_prometeu, "_placar_unificado", lambda: [modelo("bom:1.7b", 1.3, 80, 40)])
    assert prometeu_leve.atual() == "bom:1.7b"
