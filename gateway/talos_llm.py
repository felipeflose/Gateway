"""Chamadas de LLM e erros por hora, para o gráfico do Talos."""
from . import db


def llm_24h(agora: float) -> list[dict]:
    hora_fim = int(agora // 3600) * 3600
    horas = [hora_fim - i * 3600 for i in range(23, -1, -1)]
    baldes = {h: {"ts": min(agora, float(h + 1800)), "hora": float(h), "llm": 0, "erros": 0} for h in horas}
    for r in db.query("SELECT status, created_at FROM ai_tasks WHERE created_at>=? AND status IN ('completed','failed')", (float(horas[0]),)):
        h = int(r["created_at"] // 3600) * 3600
        if h in baldes:
            baldes[h]["llm"] += 1
            baldes[h]["erros"] += r["status"] == "failed"
    return [baldes[h] for h in horas]
