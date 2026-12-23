"""Modelo que entra em laço de repetição leva nota zero na tarefa; a prova não fica adiada para sempre."""
from gateway import arena_prometeu


def _erro(texto):
    return lambda model, prompt, funcao: ("", 1.0, texto)


def test_laco_de_repeticao_conta_como_resposta_errada():
    r = arena_prometeu.avaliar_modelo(
        "modelo-em-laco:1b", funcoes=["juiz_kpi"],
        chamar_fn=_erro("Ollama [modelo-em-laco:1b]: prediction aborted, token repeat limit reached"))
    assert r["ok"] is True
    assert r["boletim"]["juiz_kpi"]["nota_pct"] == 0.0


def test_fila_ocupada_continua_inconclusiva():
    r = arena_prometeu.avaliar_modelo(
        "modelo-sem-vez:1b", funcoes=["juiz_kpi"], chamar_fn=_erro("fila ocupada: sem vez em 600 s"))
    assert r["status"] == "inconclusiva"
    assert r["boletim"] == {}
