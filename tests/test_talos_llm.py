"""Chamadas de LLM e erros por hora, para o 2º gráfico do Talos (Felipe, 29/12/2026)."""
from gateway import db, talos_llm

AGORA = 1_800_000_000.0


def test_conta_chamadas_e_erros_por_hora():
    h1 = int((AGORA - 3600) // 3600) * 3600
    linhas = [("a", "completed", h1 + 10), ("b", "failed", h1 + 20), ("c", "completed", h1 + 30),
              ("d", "cancelled", h1 + 40), ("e", "queued", h1 + 50), ("f", "failed", AGORA - 30 * 3600)]
    for i, st, ts in linhas:
        db.execute("INSERT INTO ai_tasks(task_id,status,created_at) VALUES(?,?,?)", ("llm-" + i, st, ts))
    s = talos_llm.llm_24h(AGORA)
    assert len(s) == 24 and s == sorted(s, key=lambda x: x["hora"])
    h = {int(x["hora"]): x for x in s}[h1]
    assert (h["llm"], h["erros"]) == (3, 1)
    assert sum(x["llm"] for x in s) == 3 and sum(x["erros"] for x in s) == 1
    assert all(x["ts"] <= AGORA for x in s)
