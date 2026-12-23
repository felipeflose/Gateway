from gateway.promover import promover


def rodar(qa_sobe=True, qa_ok=True, prod=(True,), prod_ok=True):
    chamadas, respostas = [], list(prod)

    def sobe_qa(sha):
        chamadas.append(("qa", sha))
        if isinstance(qa_sobe, Exception):
            raise qa_sobe
        return qa_sobe

    def sobe_prod(sha):
        chamadas.append(("prod", sha))
        r = respostas.pop(0) if respostas else True
        if isinstance(r, Exception):
            raise r
        return r

    saude = [prod_ok, True]
    r = promover("novo", sobe_qa=sobe_qa, saudavel_qa=lambda: qa_ok, sobe_prod=sobe_prod,
                 saudavel_prod=lambda: saude.pop(0), sha_prod=lambda: "velho")
    return r, chamadas


def esperado(status):
    return {"status": status, "sha": "novo", "anterior": "velho"}


def test_passou_no_qa_vai_para_prod():
    assert rodar() == (esperado("promovido"), [("qa", "novo"), ("prod", "novo")])


def test_qa_nao_sobe_prod_intocada():
    assert rodar(qa_sobe=False) == (esperado("reprovado_qa"), [("qa", "novo")])


def test_qa_doente_prod_intocada():
    assert rodar(qa_ok=False) == (esperado("reprovado_qa"), [("qa", "novo")])


def test_qa_estoura_erro_prod_intocada():
    assert rodar(qa_sobe=RuntimeError("x")) == (esperado("reprovado_qa"), [("qa", "novo")])


def test_prod_nao_sobe_volta_a_anterior():
    r, c = rodar(prod=(False, True))
    assert r == esperado("revertido")
    assert c == [("qa", "novo"), ("prod", "novo"), ("prod", "velho")]


def test_prod_doente_volta_a_anterior():
    r, c = rodar(prod_ok=False)
    assert r == esperado("revertido")
    assert c[-1] == ("prod", "velho")


def test_prod_estoura_erro_volta_a_anterior():
    r, _ = rodar(prod=(RuntimeError("x"), True))
    assert r == esperado("revertido")


def test_volta_tambem_falha():
    r, _ = rodar(prod=(False, False))
    assert r == esperado("prod_caida")
