"""Quíron cuida da memória do Mac: mede o que causa o travamento e puxa o freio da fila antes dele."""
from pathlib import Path

from . import audit, db, macmem

JANELA_S = 180
AVISOS_PARA_FREAR = 2
AVISOS = []
RELATORIOS = Path("/Library/Logs/DiagnosticReports")
PADROES = ("configd-*.ips", "WindowServer-*.ips", "panic-full-*.panic")
MESMO_TRAVAMENTO_S = 600     # um travamento deixa mais de um relatório (21/12: WindowServer e configd, com 8 s)


def agir(q, agora):
    recentes = [a for a in AVISOS if agora - a <= JANELA_S]
    recentes.append(agora)
    AVISOS[:] = recentes
    if len(AVISOS) < AVISOS_PARA_FREAR:
        return None
    task_id = q.frear()
    if task_id is None:
        return None
    AVISOS.clear()
    audit.record("quiron", "freio_memoria", ref=task_id)
    return task_id


def _eventos_24h(acao, agora):
    r = db.one("SELECT COUNT(*) AS n FROM audit_events WHERE action=? AND ts>?", (acao, agora - 86400))
    return r["n"]


def _trocas_1h(agora):
    linhas = db.query(
        "SELECT model FROM ai_tasks WHERE started_at>? "
        "AND model NOT LIKE ? AND model NOT LIKE ? AND model NOT LIKE ? AND model NOT LIKE ? "
        "AND NOT (status = 'failed' AND ("
        "LOWER(COALESCE(error, '')) LIKE '%não está no ssd%' "
        "OR LOWER(COALESCE(error, '')) LIKE '%download falhou%' "
        "OR LOWER(COALESCE(error, '')) LIKE '%faxina do ssd%')) "
        "ORDER BY started_at",
        (agora - 3600, "nvidia/%", "claude/%", "agy/%", "whisper%"),
    )
    modelos = [x["model"] for x in linhas]
    return sum(1 for a, b in zip(modelos, modelos[1:]) if a != b)


def _travamentos_7d(agora, pasta):
    quando = sorted(t for padrao in PADROES for p in Path(pasta).glob(padrao)
                    if agora - (t := p.stat().st_mtime) <= 7 * 86400)
    return sum(1 for i, t in enumerate(quando) if not i or t - quando[i - 1] > MESMO_TRAVAMENTO_S)


def metricas(agora, pasta=RELATORIOS):
    mem = macmem.estado()
    linhas = [
        ("travamentos_7d", "Travamentos do Mac em 7 dias", _travamentos_7d(agora, pasta), "<=", 0),
        ("critico_sem_alivio_24h", "Memória crítica sem alívio em 24 h", _eventos_24h("memory_critical", agora), "<=", 0),
        ("swap_gb", "Swap em uso (GB)", mem["swap_gb"], "<=", 4.5),
        ("wired_gb", "Memória presa (GB)", mem["wired_gb"], "<=", 12.5),
        ("livre_gb", "Memória livre (GB)", mem["livre_gb"], ">=", 1.5),
        ("trocas_modelo_1h", "Trocas de modelo em 1 h", _trocas_1h(agora), "<=", 20),
        ("cedeu_a_vez_24h", "Tarefas cortadas para ceder a vez em 24 h", _eventos_24h("cedeu_a_vez", agora), "<=", 40),
        ("freios_24h", "Freios puxados em 24 h", _eventos_24h("freio_memoria", agora), "<=", 3),
    ]
    return [{"id": i, "nome": n, "valor": v, "meta": f"{sinal} {meta}", "ok": v <= meta if sinal == "<=" else v >= meta}
            for i, n, v, sinal, meta in linhas]


def ronda(agora, pasta=RELATORIOS):
    valores = {m["id"]: m["valor"] for m in metricas(agora, pasta)}
    hist = db.kv_get("quiron_memoria_hist") or []
    if hist and valores["travamentos_7d"] > hist[-1]["valores"]["travamentos_7d"]:
        from . import atlas
        atlas.criar_delegacao(
            alvo="quiron:memoria",
            titulo="Mac travou de novo por falta de memória",
            acao_pedida="Ler o relatório novo em /Library/Logs/DiagnosticReports e dizer por que o freio do Quíron não bastou.",
            contexto=str(valores),
            prioridade="critica",
            app="gateway",
            arquivos_sugeridos="gateway/quiron_memoria.py, gateway/ai_queue.py, gateway/macmem.py",
            origem="semideus",
        )
    hist.append({"quando": agora, "valores": valores})
    db.kv_set("quiron_memoria_hist", hist[-288:])
    return valores
