"""O Prometeu pede a vez ao Zeus por modelo, com o porquê. Sem resposta do Zeus, a prova segue no fim da fila."""
from gateway import prometeu_pedido as p


def test_pede_com_o_que_falta_e_o_que_a_internet_diz():
    pedidos = []
    r = p.pedir_vez("a:7b", ["devsecops", "juiz_kpi"], pesquisar=lambda m: {"resumo": f"{m} é bom em código.", "fontes": ["https://ollama.com/library/a"]},
                    pedir=lambda ag, mot: pedidos.append((ag, mot)) or {"motivo": mot, "ate": 1})
    assert pedidos == [("prometeu", "testar a:7b: faltam 2 de 6 provas (devsecops, juiz_kpi). Sobre ele: a:7b é bom em código. Fonte: https://ollama.com/library/a")]
    assert r == pedidos[0][1]


def test_sem_nada_na_internet_diz_que_nao_achou():
    r = p.pedir_vez("a:7b", ["sql_dados"], pesquisar=lambda m: {"resumo": "", "fontes": []}, pedir=lambda ag, mot: {})
    assert r == "testar a:7b: faltam 1 de 6 provas (sql_dados). Nada encontrado sobre ele na internet."


def test_nada_falta_nao_pede():
    assert p.pedir_vez("a:7b", [], pesquisar=lambda m: 1 / 0, pedir=lambda ag, mot: 1 / 0) is None


def test_zeus_fora_nao_impede_a_prova():
    assert p.pedir_vez("a:7b", ["sql_dados"], pesquisar=lambda m: {"resumo": "", "fontes": []}, pedir=lambda ag, mot: 1 / 0) is None


def test_busca_fora_ainda_pede():
    r = p.pedir_vez("a:7b", ["sql_dados"], pesquisar=lambda m: 1 / 0, pedir=lambda ag, mot: {})
    assert r.endswith("Nada encontrado sobre ele na internet.")
