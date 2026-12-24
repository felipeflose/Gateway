from gateway.processo_evento import H, evento

AGORA = 1_000_000_000.0


def linha(horas, situacao="ok", alvo=None):
    return {"inicio": AGORA - horas * H, "fim": None, "situacao": situacao, "alvo": alvo}


def valores(ls):
    return {i["id"]: i for i in evento(ls, AGORA)}


def test_ordem_e_vazio():
    r = evento([], AGORA)
    assert [i["id"] for i in r] == ["sequencia", "parados", "silencio", "concentracao", "ultimo_ok"]
    assert {i["cor"] for i in r} == {"cinza"}


def test_rotina_diaria_verde():
    r = valores([linha(24 * d + 1, alvo=str(d)) for d in range(7)])
    assert r["sequencia"]["valor"] == 0 and r["parados"]["valor"] == 0 and r["silencio"]["valor"] == 24.0
    assert r["ultimo_ok"]["valor"] == 1.0 and {i["cor"] for i in r.values()} == {"verde"}


def test_falhas_depois_do_ultimo_acerto():
    r = valores([linha(h, "ruim") for h in (1, 2, 3, 4)] + [linha(60)] + [linha(70, "ruim")])
    assert r["sequencia"]["valor"] == 4 and r["sequencia"]["cor"] == "vermelho"
    assert r["ultimo_ok"]["valor"] == 60.0 and r["ultimo_ok"]["cor"] == "vermelho"


def test_nunca_acertou():
    r = valores([linha(1, "ruim"), linha(2, "ruim"), linha(3, "outro")])
    assert r["sequencia"]["valor"] == 2 and r["ultimo_ok"]["valor"] is None


def test_silencio_ate_agora_e_concentracao():
    r = valores([linha(100 + h, alvo="a" if h else "b") for h in range(5)])
    assert r["silencio"]["valor"] == 100.0 and r["concentracao"]["valor"] == 80.0 and r["parados"]["valor"] == 6
