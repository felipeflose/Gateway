from pathlib import Path

from gateway import panteao, relacoes, semideuses

PASTA = Path(__file__).resolve().parents[1] / "gateway"
TODOS = set(panteao.PANTEAO) | set(semideuses.SEMIDEUSES) | {"olimpo", "iris", "hercules", "iolau"}


def _pares(servico):
    return {(r["de"], r["para"]) for r in relacoes.mapa() if r["servico"] == servico}


def test_lista_todos_os_agentes():
    assert set(relacoes.agentes()) == TODOS
    assert len(relacoes.agentes()) == len(TODOS)


def test_todo_agente_pede_llm_fila_prioridade_e_banco():
    for servico, quem in (("llm", "prometeu"), ("fila", "cerbero"), ("prioridade", "zeus"), ("banco", "demeter")):
        assert _pares(servico) == {(a, quem) for a in TODOS if a != quem}, servico


def test_disco_card_e_orquestracao():
    assert _pares("disco") == {("prometeu", "hestia"), ("cerbero", "hestia")}
    assert _pares("card") == {(a, "odisseu") for a in semideuses.SEMIDEUSES}
    assert _pares("orquestracao") == {("olimpo", a) for a in panteao.PANTEAO}


def test_escalonamento_segue_o_panteao():
    assert _pares("escalonamento") == {(a, v["n2_id"]) for a, v in panteao.PANTEAO.items()}


def test_de_um_agente():
    perseu = relacoes.de("investigador")
    assert {"com": "prometeu", "servico": "llm"} in perseu
    assert {"com": "odisseu", "servico": "card"} in perseu
    assert relacoes.de("nao-existe") == []
    for agente in TODOS:
        assert relacoes.de(agente), agente


def test_prova_existe_no_codigo():
    for r in relacoes.mapa():
        arquivo, trecho = r["prova"].split(":", 1)
        assert trecho in (PASTA / arquivo).read_text(encoding="utf-8"), r


def test_asclepio_cuida_do_manual_de_quem_tem_manual():
    pares = _pares("manual")
    assert ("prometeu", "asclepio") in pares and ("investigador", "asclepio") in pares
    assert ("hercules", "asclepio") not in pares          # sem manual, não passa por lá
    assert {("asclepio", "palamedes")} == _pares("confirmacao")
    assert {("asclepio", "mentor")} == _pares("execucao")
