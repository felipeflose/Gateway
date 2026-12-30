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
