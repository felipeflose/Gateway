from gateway.processo_comuns import D, comuns, ind, por_dia, semana, taxa

AGORA = 100 * D


def linha(dias, situacao="ok", alvo=None, fim=None):
    return {"inicio": AGORA - dias * D, "fim": fim, "situacao": situacao, "alvo": alvo}


def pega(lista, id):
    return next(i for i in lista if i["id"] == id)


def test_ind_cores():
    assert ind("a", "A", None, "%", 90.0)["cor"] == "cinza"
    assert ind("a", "A", 90, "%", 90.0)["cor"] == "verde"
    assert ind("a", "A", 89.9, "%", 90.0)["cor"] == "vermelho"
    assert ind("a", "A", 3.1, "x", 0.3, 3.0)["cor"] == "vermelho"
    assert ind("a", "A", 1 / 3, "x")["valor"] == 0.33
    assert set(ind("a", "A", 1, "x")) == {"id", "nome", "valor", "unidade", "minimo", "maximo", "cor"}


def test_semana_e_por_dia():
    ls = [linha(0.5), linha(6.9), linha(7.0), linha(13.9), linha(14.5), linha(20)]
    assert len(semana(ls, AGORA)) == 2
    assert len(semana(ls, AGORA, 1)) == 2
    d = por_dia(ls, AGORA)
    assert len(d) == 15 and d[0] == 1 and d[6] == 1 and d[7] == 1 and d[13] == 1 and d[14] == 1 and sum(d) == 5


def test_taxa_ignora_aberto_e_outro_e_pede_cinco():
    assert taxa([linha(1)] * 4 + [linha(1, "aberto")] * 9) is None
    assert taxa([linha(1)] * 4 + [linha(1, "ruim"), linha(1, "outro")]) == 80.0


def test_comuns_vazio_e_cinza():
    r = comuns([], AGORA)
    assert [i["id"] for i in r] == ["ritmo", "controle", "acerto", "tendencia", "repeticao"]
    assert {i["cor"] for i in r} == {"cinza"}


def test_comuns_estavel_e_verde():
    ls = [linha(d + 0.5, alvo=f"{d}-{n}") for d in range(15) for n in range(4)]
    r = comuns(ls, AGORA)
    assert {i["cor"] for i in r} == {"verde"}
    assert pega(r, "ritmo")["valor"] == 1.0 and pega(r, "controle")["valor"] == 0.0


def test_queda_do_acerto_e_repeticao():
    ls = [linha(1, "ruim", "a") for _ in range(10)] + [linha(8) for _ in range(10)]
    r = comuns(ls, AGORA)
    assert pega(r, "acerto")["valor"] == 0.0 and pega(r, "tendencia")["valor"] == -100.0
    assert pega(r, "repeticao")["valor"] == 90.0


def test_menos_e_bom_nao_acusa_queda():
    ls = [linha(d + 0.5) for d in range(1, 15) for _ in range(20)]
    normal, menos = comuns(ls, AGORA), comuns(ls, AGORA, menos_e_bom=True)
    assert pega(normal, "ritmo")["cor"] == "vermelho" and pega(normal, "controle")["cor"] == "vermelho"
    assert pega(menos, "ritmo")["cor"] == "verde" and pega(menos, "controle")["valor"] == 0.0
