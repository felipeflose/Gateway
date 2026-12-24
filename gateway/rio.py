"""Números do gráfico fluvial do Jano. Até "dev" conta cards do Jira; QA e prod contam entregas do Jano."""
from __future__ import annotations


def contar(issues: list, historico: list) -> dict:
    tipos = [(i["fields"]["issuetype"]["name"], i["fields"]["status"]["name"]) for i in issues]
    cards = [status for tipo, status in tipos if tipo != "Epic"]
    a_fazer, feitos = cards.count("Tarefas pendentes"), cards.count("Concluído")
    prod = sum(h.get("status") == "promovido" for h in historico)
    return {"epicos": len(tipos) - len(cards), "cards": len(cards), "a_fazer": a_fazer,
            "dev": len(cards) - a_fazer - feitos, "feitos": feitos,
            "qa": len(historico), "prod": prod, "recusadas": len(historico) - prod}
