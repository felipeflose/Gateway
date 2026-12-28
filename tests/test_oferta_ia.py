"""Oferta de IA: só oferece quem provou que é bom naquela função."""
from gateway import oferta_ia as o


def p(model, funcao, nota, lat=5.0):
    return {"model": model, "funcao": funcao, "nota_pct": nota, "latencia_s": lat}


def test_oferece_o_melhor_que_provou():
    r = o.decidir("sql_dados", [p("a:7b", "sql_dados", 80), p("b:7b", "sql_dados", 90), p("c:7b", "sql_dados", 100)], ["a:7b", "b:7b"])
    assert (r["situacao"], r["model"], r["nota"]) == ("tem", "b:7b", 90.0)      # c:7b não está instalado


def test_empate_fica_com_o_mais_rapido():
    r = o.decidir("sql_dados", [p("a:7b", "sql_dados", 80, 9), p("b:7b", "sql_dados", 80, 3)], ["a:7b", "b:7b"])
    assert r["model"] == "b:7b"


def test_75_exato_ja_e_bom():
    assert o.decidir("sdd_spec", [p("a:7b", "sdd_spec", 75)], ["a:7b"])["situacao"] == "tem"


def test_todas_provaram_e_nenhuma_e_boa_nao_oferece_e_explica():
    r = o.decidir("codigo_patch", [p("a:7b", "codigo_patch", 50), p("b:14b", "codigo_patch", 66.7)], ["a:7b", "b:14b", "nomic-embed-text"])
    assert r["situacao"] == "nao_tem" and r["model"] is None
    for pedaco in ("codigo_patch", "75%", "b:14b fez 66.7%", "a:7b fez 50.0%"):
        assert pedaco in r["motivo"]


def test_falta_prova_nao_e_nao_temos():
    r = o.decidir("codigo_patch", [p("a:7b", "codigo_patch", 50)], ["a:7b", "b:14b"])
    assert r["situacao"] == "em_prova" and r["model"] is None and "b:14b" in r["motivo"]


def test_nota_de_outra_funcao_nao_conta():
    assert o.decidir("codigo_patch", [p("a:7b", "sql_dados", 100)], ["a:7b"])["situacao"] == "em_prova"


def test_sem_modelo_instalado_e_em_prova():
    assert o.decidir("codigo_patch", [], [])["situacao"] == "em_prova"
