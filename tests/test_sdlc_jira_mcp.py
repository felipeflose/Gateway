import json
from types import SimpleNamespace
from gateway import sdlc_agente, sdlc_jira_mcp


def _falso(resposta):
    pedidos = []

    def rodar(cmd, **k):
        pedidos.append(cmd)
        return SimpleNamespace(stdout=json.dumps({"is_error": False, "result": resposta}), returncode=0)
    return rodar, pedidos


def test_buscar_devolve_issues_e_usa_so_o_mcp(monkeypatch):
    monkeypatch.setattr(sdlc_jira_mcp, "_claude_bin", lambda: "/bin/claude")
    issues = [{"key": "KAN-5", "fields": {"labels": ["sdlc", "demo", "pronto-para-ia"], "description": "x"}}]
    rodar, pedidos = _falso("aqui: " + json.dumps(issues))
    j = sdlc_jira_mcp.JiraMcp(rodar=rodar)
    assert j.buscar("labels = x") == issues
    cmd = pedidos[0]
    assert cmd[cmd.index("--allowedTools") + 1] == "mcp__claude_ai_Atlassian_MCP"
    assert cmd[cmd.index("--model") + 1] == "haiku" and j.intervalo == 1800


def test_sem_token_o_agente_usa_o_mcp(monkeypatch):
    monkeypatch.delenv("GATEWAY_JIRA_TOKEN", raising=False)
    assert type(sdlc_agente._jira()).__name__ == "JiraMcp"
    monkeypatch.setenv("GATEWAY_JIRA_TOKEN", "t")
    assert type(sdlc_agente._jira()).__name__ == "Jira"


def test_rodada_le_cards_pelo_buscar_do_jira():
    class J:
        def buscar(self, jql):
            return []
    assert sdlc_agente._rodada(J()) is None
