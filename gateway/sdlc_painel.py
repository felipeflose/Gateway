from fastapi import APIRouter, Depends, HTTPException
from . import auth, db, sdlc_tabela

router = APIRouter()

@router.get("/v1/sdlc")
def sdlc_publico():
    return _estado()


@router.get("/v1/admin/sdlc")
def sdlc_status(_: str = Depends(auth.require_admin)):
    return _estado()


def _estado():
    tarefas = db.query("SELECT task_id AS id, model, status, created_at, started_at, finished_at FROM ai_tasks WHERE category = ? ORDER BY created_at DESC LIMIT 40", ("sdlc",))
    tarefas = [{"id": t["id"], "model": t["model"], "status": t["status"], "created_at": t["created_at"], "started_at": t["started_at"], "finished_at": t["finished_at"], "segundos": round((t["finished_at"] or t["started_at"] or t["created_at"]) - (t["started_at"] or t["created_at"]))} for t in tarefas]
    execucoes = db.kv_get("sdlc_execucoes") or []
    return {"tarefas": tarefas, "execucoes": execucoes, "ultima_rodada": db.kv_get("sdlc_ultima_rodada"),
            "metricas": _guardar(_metricas(execucoes, db.kv_get("sdlc_partes") or [])),
            "agora": db.kv_get("sdlc_agora"), "passos": db.kv_get("sdlc_passos") or [],
            "perfis": db.kv_get("sdlc_perfis") or {}}


def _culpa(itens, chave):
    """Cada falha ganha um dono. Passou depois com a MESMA spec: falha do modelo. Só passou depois que a spec
    mudou: falha do Claude (a spec estava errada). Ainda não passou: em aberto."""
    modelo = claude = aberto = 0
    for i, p in enumerate(itens):
        if p.get("ok"):
            continue
        depois = next((q for q in itens[i + 1:] if q.get(chave) == p.get(chave) and q.get("ok")), None)
        if depois is None:
            aberto += 1
        elif depois.get("spec", "") != p.get("spec", ""):
            claude += 1
        else:
            modelo += 1
    return modelo, claude, aberto


def _nota(partes, agora=None):
    from . import sdlc_nota  # aqui dentro: sdlc_nota importa _culpa deste arquivo
    return sdlc_nota.nota(partes, agora)


def _guardar(metricas):
    from . import sdlc_nota
    return sdlc_nota.guardar(metricas)


def _metricas(execucoes, partes):
    fim = [e for e in execucoes if e.get("status") in ("aprovado", "aplicado", "reprovado", "falhou")]
    ok = [e for e in fim if e["status"] in ("aprovado", "aplicado")]
    pct = lambda a, b: round(100 * a / b) if b else None
    por_modelo = {}
    for p in partes:
        if p.get("ok"):
            por_modelo[p["modelo"]] = por_modelo.get(p["modelo"], 0) + 1
    tempos = [e["fim"] - e["inicio"] for e in fim if e.get("fim") is not None and e.get("inicio") is not None]
    minutos_modelo = round(sum(p.get("segundos", 0) for p in partes) / 60, 1)
    minutos_em_falha = round(sum(p.get("segundos", 0) for p in partes if not p.get("ok")) / 60, 1)
    pct_tempo_em_falha = pct(minutos_em_falha, minutos_modelo)
    partes_copiadas = sum(1 for p in partes if p.get("ok") and p.get("copiado"))
    partes_do_modelo = sum(1 for p in partes if p.get("ok") and not p.get("copiado", False))
    return {"cards": len(fim), "cards_aprovados_pct": pct(len(ok), len(fim)),
            "cards_primeira_volta_pct": pct(sum(1 for e in ok if e.get("voltas") == 1), len(fim)),
            "cards_tech_lead_ajustou": sum(1 for e in execucoes if e.get("motivo") == "tech lead ajustou"),
            "cards_minutos_medio": round(sum(tempos) / 60 / len(tempos), 1) if tempos else None,
            "partes": len(partes), "partes_ok_pct": pct(sum(1 for p in partes if p.get("ok")), len(partes)),
            "partes_primeira_volta_pct": pct(sum(1 for p in partes if p.get("ok") and p.get("volta") == 1), len(partes)),
            "partes_por_modelo": por_modelo, **_falhas(execucoes, partes),
            "modelo_estilo": sdlc_tabela.modelo_estilo(partes), "nota": _nota(partes),
            "roi": {"minutos_modelo": minutos_modelo, "minutos_em_falha": minutos_em_falha,
                    "pct_tempo_em_falha": pct_tempo_em_falha, "partes_copiadas": partes_copiadas,
                    "partes_do_modelo": partes_do_modelo}}


def _falhas(execucoes, partes):
    cards = [{"key": e.get("key"), "ok": e.get("status") in ("aprovado", "aplicado")} for e in execucoes
             if e.get("status") in ("aprovado", "aplicado", "reprovado", "falhou")]
    pm, pc_, pa = _culpa(partes, "parte")
    cm, cc, ca = _culpa(cards, "key")
    return {"falhas_modelo": pm + cm, "falhas_claude": pc_ + cc, "falhas_abertas": pa + ca}


@router.post("/v1/admin/sdlc/{key}/aplicar")
def sdlc_aplicar(key: str, _: str = Depends(auth.require_admin)):
    from . import sdlc_agente
    from .sdlc import SdlcErro
    try:
        return sdlc_agente.aplicar(key, sdlc_agente._jira())
    except SdlcErro as e:
        raise HTTPException(409, str(e))


@router.on_event("startup")
def _ligar_agente():
    from . import sdlc_agente
    sdlc_agente.start_worker()
