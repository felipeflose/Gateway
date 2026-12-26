from gateway import homero_ficha as h

FATOS = {"mito": "Cão do Hades.", "papel": "Guarda a fila do Felipe.", "relacoes": "prometeu (llm)", "numeros": "10 tarefas"}
SECOES = ["O mito", "Aparência", "Personalidade e voz", "Aqui no Gateway", "Relações", "Conflitos e fraquezas",
          "Episódios", "Ganchos para histórias"]
COMPLETA = "\n\n".join(f"## {s}\ntexto" for s in SECOES)


def test_secoes_na_ordem():
    assert h.SECOES == SECOES


def test_prompt_leva_nome_fatos_e_secoes():
    p = h.montar_prompt("Cérbero", FATOS)
    assert "Cérbero" in p and "Cão do Hades." in p and "prometeu (llm)" in p and "10 tarefas" in p
    assert all(f"## {s}" in p for s in SECOES)
    assert "Não invente" in p


def test_prompt_nao_leva_o_nome_do_dono():
    p = h.montar_prompt("Cérbero", FATOS)
    assert "Felipe" not in p
    assert "Guarda a fila do o dono." in p


def test_faltando():
    assert h.faltando(COMPLETA) == []
    assert h.faltando("## O mito\ntexto") == SECOES[1:]
    assert h.faltando("") == SECOES
