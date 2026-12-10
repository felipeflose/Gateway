from gateway import sdlc_laco as l

SPEC = "Em `calc.py`, acrescente no fim, sem mexer em `soma`:\ndef dobro(x)"


def test_reprovacao_sem_trecho_da_spec_nao_vale():
    assert not l._reprovacao_valida(SPEC, "REPROVADO: a função dobro não foi definida antes de ser chamada")
    assert not l._reprovacao_valida(SPEC, "REPROVADO: ok")
    assert not l._reprovacao_valida(SPEC, "APROVADO")


def test_reprovacao_citando_a_spec_vale():
    assert l._reprovacao_valida(SPEC, 'REPROVADO: "acrescente no fim, sem mexer em `soma`" — o diff mudou soma')
    assert l._reprovacao_valida(SPEC, "REPROVADO: acrescente no fim,   sem mexer - mudou soma")
