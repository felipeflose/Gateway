import json
from types import SimpleNamespace

from gateway import sdlc_jira_mcp


def test_jira_mcp_cria_e_devolve_a_key(monkeypatch):
    monkeypatch.setattr(sdlc_jira_mcp, "_claude_bin", lambda: "/bin/claude")
    pedidos = []

    def rodar(cmd, **k):
        pedidos.append(cmd)
        return SimpleNamespace(stdout=json.dumps({"is_error": False, "result": '{"key": "KAN-77"}'}), returncode=0)

    j = sdlc_jira_mcp.JiraMcp(rodar=rodar)
    assert j.criar("KAN-1", "[demo] T1", "**Spec:** card", ["sdlc", "demo", "pronto-para-ia"]) == "KAN-77"
    assert "filha do épico KAN-1" in pedidos[0][2] and "pronto-para-ia" in pedidos[0][2]
