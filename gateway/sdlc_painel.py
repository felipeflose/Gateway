import datetime
import time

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
    metricas = _metricas(execucoes, db.kv_get("sdlc_partes") or [])
    metricas["fila"] = _fila()
    metricas = _guardar(metricas)
    
    # Add worker_status and specs_recentes for the enhanced dashboard
    agora = db.kv_get("sdlc_agora") or {}
    caixa_ultima = db.kv_get("sdlc_caixa_ultima") or []
    specs_recentes = []
    for c in caixa_ultima[-10:]:  # últimas 10 specs
        specs_recentes.append({
            "app": c.get("app"),
            "spec": c.get("spec"),
            "cards": c.get("cards", []),
            "erro": c.get("erro", "")
        })
    
    from . import sdlc_metricas
    return {"tarefas": tarefas, "execucoes": execucoes, "ultima_rodada": db.kv_get("sdlc_ultima_rodada"),
            "metricas": metricas, "nota_hist": db.kv_get("sdlc_nota_hist") or [],
            "dora": sdlc_metricas.metricas_dora(janela_dias=7),
            "dora_30d": sdlc_metricas.metricas_dora(janela_dias=30),
            "agora": agora, "passos": db.kv_get("sdlc_passos") or [],
            "perfis": db.kv_get("sdlc_perfis") or {},
            "worker_status": agora,
            "specs_recentes": specs_recentes}


def _culpa(itens, chave):
    """Cada falha ganha um dono. Passou depois com a MESMA spec: falha do modelo. Só passou depois que a spec
    mudou: falha do Claude (a spec estava errada). Ainda não passou: em aberto.
    Se o item diz de qual card veio (alvo), a conta é feita dentro do card: parte 1 de um card não se mistura com
    a parte 1 de outro."""
    modelo = claude = aberto = 0
    for i, p in enumerate(itens):
        if p.get("ok"):
            continue
        mesmo = _chave_do_item(p, chave)
        depois = next((q for q in itens[i + 1:] if _chave_do_item(q, chave) == mesmo and q.get("ok")), None)
        if depois is None:
            aberto += 1
        elif depois.get("spec", "") != p.get("spec", ""):
            claude += 1
        else:
            modelo += 1
    return modelo, claude, aberto


def _chave_do_item(item, chave):
    alvo = item.get("alvo")
    return (alvo, item.get(chave)) if alvo else item.get(chave)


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
    status = {}
    for e in execucoes:
        if e.get("status"):
            status[e["status"]] = status.get(e["status"], 0) + 1
    tempos_ok = [e["fim"] - e["inicio"] for e in ok if e.get("fim") is not None and e.get("inicio") is not None]
    return {"cards": len(fim), "cards_aprovados_pct": pct(len(ok), len(fim)),
            "cards_primeira_volta_pct": pct(sum(1 for e in ok if e.get("voltas") == 1), len(fim)),
            "cards_tech_lead_ajustou": sum(1 for e in fim if e.get("motivo") == "tech lead ajustou"),
            "cards_minutos_medio": round(sum(tempos) / 60 / len(tempos), 1) if tempos else None,
            "cards_por_status": status,
            "cards_voltas_media": round(sum((e.get("voltas") or 0) for e in fim) / len(fim), 1) if fim else None,
            "cards_retrabalho_pct": pct(sum(1 for e in ok if (e.get("voltas") or 0) > 1), len(ok)),
            "cards_minutos_aprovado": round(sum(tempos_ok) / 60 / len(tempos_ok), 1) if tempos_ok else None,
            "cards_por_dia": _por_dia(fim),
            "partes": len(partes), "partes_ok_pct": pct(sum(1 for p in partes if p.get("ok")), len(partes)),
            "partes_primeira_volta_pct": pct(sum(1 for p in partes if p.get("ok") and p.get("volta") == 1), len(partes)),
            "partes_por_modelo": por_modelo, "por_modelo": _por_modelo(partes),
            "parte_mais_longa_s": max((p.get("segundos", 0) for p in partes), default=0),
            **_falhas(execucoes, partes),
            "modelo_estilo": sdlc_tabela.modelo_estilo(partes), "nota": _nota(partes),
            "roi": {"minutos_modelo": minutos_modelo, "minutos_em_falha": minutos_em_falha,
                    "pct_tempo_em_falha": pct_tempo_em_falha, "partes_copiadas": partes_copiadas,
                    "partes_do_modelo": partes_do_modelo,
                    "partes_do_modelo_pct": pct(partes_do_modelo, partes_copiadas + partes_do_modelo),
                    "minutos_por_card_aprovado": round(sum(tempos_ok) / 60 / len(ok), 1) if ok and tempos_ok else None}}


def _por_modelo(partes):
    """Rodadas, aprovação, primeira volta e tempo por modelo — o que a tabela do painel precisa."""
    acc = {}
    for p in partes:
        modelo = p.get("modelo") or "?"
        a = acc.setdefault(modelo, {"rodadas": 0, "ok": 0, "primeira_volta": 0, "segundos": 0})
        a["rodadas"] += 1
        if p.get("ok"):
            a["ok"] += 1
            if p.get("volta") == 1:
                a["primeira_volta"] += 1
        a["segundos"] += p.get("segundos", 0) or 0
    pct = lambda a, b: round(100 * a / b) if b else None
    return {modelo: {"rodadas": a["rodadas"], "ok": a["ok"], "falhas": a["rodadas"] - a["ok"],
                     "ok_pct": pct(a["ok"], a["rodadas"]),
                     "primeira_volta_pct": pct(a["primeira_volta"], a["rodadas"]),
                     "minutos": round(a["segundos"] / 60, 1),
                     "segundos_medio": round(a["segundos"] / a["rodadas"]) if a["rodadas"] else None}
            for modelo, a in acc.items()}


def _por_dia(fim, agora=None, dias=7):
    """Cards finalizados (e aprovados) por dia: o ritmo da esteira, não o acumulado."""
    agora = agora or time.time()
    hoje = datetime.date.fromtimestamp(agora)
    serie = {}
    for i in range(dias - 1, -1, -1):
        d = (hoje - datetime.timedelta(days=i)).isoformat()
        serie[d] = {"dia": d, "cards": 0, "aprovados": 0}
    for e in fim:
        quando = e.get("fim") or e.get("inicio")
        if not quando:
            continue
        d = datetime.date.fromtimestamp(quando).isoformat()
        if d in serie:
            serie[d]["cards"] += 1
            if e.get("status") in ("aprovado", "aplicado"):
                serie[d]["aprovados"] += 1
    return list(serie.values())


def _fila(agora=None, dias=7):
    """A fila de verdade (ai_tasks): quem espera, quem roda, quanto custou cada modelo nos últimos dias."""
    agora = agora or time.time()
    desde = agora - dias * 86400
    pct = lambda a, b: round(100 * a / b) if b else None
    contagem = {r["status"]: r["n"] for r in db.query(
        "SELECT status, count(*) AS n FROM ai_tasks WHERE category = ? AND status IN ('queued', 'running') GROUP BY status",
        ("sdlc",))}
    linhas = db.query(
        "SELECT model, count(*) AS chamadas, sum(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS falhas, "
        "avg(CASE WHEN started_at IS NOT NULL THEN started_at - created_at END) AS espera, "
        "avg(CASE WHEN finished_at IS NOT NULL THEN finished_at - coalesce(started_at, created_at) END) AS segundos "
        "FROM ai_tasks WHERE category = ? AND created_at >= ? GROUP BY model ORDER BY chamadas DESC",
        ("sdlc", desde))
    por = {}
    for r in linhas:
        falhas = r["falhas"] or 0
        por[r["model"]] = {"chamadas": r["chamadas"], "falhas": falhas, "falhas_pct": pct(falhas, r["chamadas"]),
                           "espera_s": round(r["espera"] or 0, 1), "segundos_medio": round(r["segundos"] or 0, 1)}
    chamadas = sum(r["chamadas"] for r in linhas)
    falhas = sum((r["falhas"] or 0) for r in linhas)
    espera = sum((r["espera"] or 0) * r["chamadas"] for r in linhas)
    return {"na_fila": contagem.get("queued", 0), "rodando": contagem.get("running", 0),
            "chamadas_7d": chamadas, "falhas_7d": falhas, "falhas_7d_pct": pct(falhas, chamadas),
            "espera_media_s": round(espera / chamadas, 1) if chamadas else None, "por_modelo": por}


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
