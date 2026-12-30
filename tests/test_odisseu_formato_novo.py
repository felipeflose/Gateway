"""Card que o Odisseu aprova ou ajusta ganha a marca do formato novo; o resto não (Felipe, 30/12/2026)."""
import pytest

from gateway import odisseu


@pytest.mark.parametrize("status,marcados", [("aprovado", ["KAN-1"]), ("ajustado", ["KAN-1"]), ("delegado", [])])
def test_marca_so_o_que_saiu_no_molde(monkeypatch, status, marcados):
    postos = []

    class Jira:
        def adicionar_label(self, key, label):
            assert label == "formato-novo"
            postos.append(key)

    monkeypatch.setattr(odisseu, "_processar_card", lambda issue, **k: {"key": "KAN-1", "status": status})
    assert odisseu.processar_card({}, jira=Jira())["status"] == status and postos == marcados
