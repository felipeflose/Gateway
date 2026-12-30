"""Card que o Odisseu aprova ou ajusta ganha a marca do formato novo; o resto não (Felipe, 30/12/2026)."""
import pytest

from gateway import claude_fila, odisseu


@pytest.mark.parametrize("status,marcados", [("aprovado", ["KAN-1"]), ("ajustado", ["KAN-1"]), ("delegado", [])])
def test_marca_so_o_que_saiu_no_molde(monkeypatch, status, marcados):
    postos = []

    class Jira:
        def adicionar_label(self, key, label):
            assert label == "formato-novo"
            postos.append(key)

    monkeypatch.setattr(odisseu, "_processar_card", lambda issue, **k: {"key": "KAN-1", "status": status})
    assert odisseu.processar_card({}, jira=Jira())["status"] == status and postos == marcados


def test_quem_escolhe_o_modelo_e_o_prometeu(monkeypatch):
    """Felipe, 30/12/2026: o Odisseu não tem modelo próprio; o status mostra o que o Prometeu escolheu."""
    monkeypatch.delenv("GATEWAY_LOCAL_PRIMEIRO", raising=False)
    monkeypatch.setattr(odisseu, "_claude_agora", lambda: "agy/rapido")
    monkeypatch.setattr(odisseu, "_arma_odisseu", lambda modelo=None: ("modelo-do-prometeu", {}))
    assert odisseu._modelo_da_vez() == "modelo-do-prometeu"
    assert odisseu.MODELO_CLAUDE == claude_fila.N2


@pytest.mark.parametrize("status,labels,categoria,volta", [
    ("aprovado", ["pronto-para-ia", "sdlc"], "new", True),
    ("ajustado", ["pronto-para-ia"], "new", True),
    ("ajustado", ["pronto-para-ia", "formato-novo"], "new", False),       # já marcado
    ("ajustado", ["pronto-para-ia"], "indeterminate", False),             # em andamento
    ("ajustado", ["sdlc"], "new", False),                                 # fora da fila da esteira
    ("delegado", ["pronto-para-ia"], "new", False),
])
def test_card_aprovado_antes_da_marca_volta_para_revisao(status, labels, categoria, volta):
    """Sem isto o Atlas, que só pega formato-novo, nunca mais vê o card já aprovado (30/12/2026: esteira parada)."""
    issue = {"key": "KAN-1", "fields": {"labels": labels, "status": {"statusCategory": {"key": categoria}}}}
    assert odisseu._falta_a_marca(issue, {"status": status}) is volta
