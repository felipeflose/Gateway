from gateway.processo_trabalho import H, trabalho

AGORA = 1_000_000_000.0


def linha(horas, dura=None, situacao="ok"):
    ini = AGORA - horas * H
    return {"inicio": ini, "fim": None if dura is None else ini + dura * H, "situacao": situacao, "alvo": None}


def valores(ls, **k):
    return {i["id"]: i for i in trabalho(ls, AGORA, **k)}


def test_ordem_e_vazio():
    r = trabalho([], AGORA)
    assert [i["id"] for i in r] == ["vazao", "estoque", "idade", "mediana", "p95"]
    assert {i["cor"] for i in r} == {"cinza"}


def test_fluxo_sadio():
    r = valores([linha(30, d) for d in (1, 2, 3, 4, 5)])
    assert r["vazao"]["valor"] == 100.0 and r["estoque"]["valor"] == 0.0 and r["idade"]["valor"] == 0.0
    assert r["mediana"]["valor"] == 3.0 and r["p95"]["valor"] == 5.0
    assert {i["cor"] for i in r.values()} == {"verde"}


def test_fila_parada():
    r = valores([linha(100, situacao="aberto") for _ in range(7)])
    assert r["vazao"]["valor"] == 0.0 and r["estoque"]["valor"] == 7.0 and r["idade"]["valor"] == 100.0
    assert {r[k]["cor"] for k in ("vazao", "estoque", "idade")} == {"vermelho"}
    assert r["mediana"]["cor"] == "cinza"


def test_aberto_antigo_conta_na_idade_e_nao_na_vazao():
    r = valores([linha(30, 1) for _ in range(5)] + [linha(24 * 20, situacao="aberto")])
    assert r["vazao"]["valor"] == 100.0 and r["idade"]["valor"] == 480.0 and r["idade"]["cor"] == "vermelho"


def test_fim_antes_do_inicio_nao_entra_e_limite_muda():
    assert valores([linha(30, -1) for _ in range(9)])["mediana"]["valor"] is None
    ls = [linha(30, 3) for _ in range(5)]
    assert valores(ls, limite_h=2.0)["mediana"]["cor"] == "vermelho"
    assert valores(ls, limite_h=2.0)["p95"]["maximo"] == 8.0
