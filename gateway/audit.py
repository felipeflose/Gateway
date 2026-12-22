"""Trilha de auditoria única. Só metadados: nunca texto, legenda, mídia, prompt, token ou segredo."""
from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Optional

from . import config, db

log = logging.getLogger("gateway")

_FIELDS = ("module", "direction", "app", "action", "target", "ref", "kind", "bytes", "status", "error", "latency_ms")


def record(module: str, action: str, *, app: Optional[str] = None, direction: Optional[str] = None,
           target: Optional[str] = None, ref: Optional[str] = None, kind: Optional[str] = None,
           bytes: Optional[int] = None, status: str = "ok", error: Optional[str] = None,
           latency_ms: Optional[int] = None) -> None:
    if error:
        error = str(error)[:300]
    row = dict(module=module, direction=direction, app=app, action=action, target=target, ref=ref, kind=kind,
               bytes=bytes, status=status, error=error, latency_ms=latency_ms)
    sql = f"INSERT INTO audit_events(ts,{','.join(_FIELDS)}) VALUES(?,{','.join('?' * len(_FIELDS))})"
    try:
        db.execute(sql, (time.time(), *[row[f] for f in _FIELDS]))
    except Exception as e:  # noqa: BLE001
        # audit_events.app aponta para apps (FK): nome que não é app (pedido com nome errado, app de outro Mac)
        # não pode fazer a auditoria se perder; grava sem a ligação e guarda o nome no erro.
        if not app or "foreign key" not in str(e).lower():
            raise
        row = {**row, "app": None, "error": (f"app desconhecida: {app}; " + (error or ""))[:300]}
        db.execute(sql, (time.time(), *[row[f] for f in _FIELDS]))
    log.info(json.dumps({"audit": row}, ensure_ascii=False))
    try:
        ficha = ficha_do_tartaro(row)
        if ficha:
            from . import tartaro
            tartaro.registrar_erro(**ficha)
    except Exception as e:  # noqa: BLE001
        log.warning("erro não chegou ao Tártaro (a Nêmesis recupera na próxima ronda): %s", e)


# Quem responde pelo erro quando a auditoria só diz o módulo
_DONO = {"ai": "cerbero", "core": "hestia", "catalog": "mnemosine", "http": "nemesis", "jira": "odisseu",
         "whatsapp": "hermes", "procs": "argos", "sdlc": "atlas"}
_CATEGORIA = {"disk_cleanup": "ssd_disco", "instalar_arma_sem_ssd": "ssd_disco", "instalar_arma": "download_modelo",
              "memory_critical": "ram_oom"}


def ficha_do_tartaro(row: dict) -> Optional[dict]:
    """Ficha do evento para o Tártaro; None se não é erro ou se quem falhou já registra a ficha completa."""
    modulo, acao = row.get("module") or "", row.get("action") or ""
    status, kind, erro = row.get("status"), str(row.get("kind") or ""), row.get("error") or ""
    if modulo == "ai":
        recusado = (status == "denied" and acao.startswith("denied_") and acao != "denied_memory"   # só espera a RAM
                    and acao != "model_delete_denied")   # recusa de apagar é proteção funcionando, não erro (17/12: já era ignorada)
        travada = acao == "cancelled" and erro.startswith("Cérbero: tarefa travada")
        falhou = status in ("error", "erro", "failed") and acao not in ("failed", "timeout_memoria")   # a fila registra
        if not (recusado or travada or falhou):
            return None
    elif status not in ("error", "erro", "failed"):
        return None
    if kind == "erro" and modulo != "cerbero":          # panteao.registrar_acao já registra
        return None
    if modulo == "http" and (kind == "404" or (kind == "502" and acao.startswith("POST /v1/ai/"))):
        return None                                     # página que não existe; tarefa que falhou já está lá
    if modulo == "nemesis" and acao == "auditar_metricas":
        return None                                     # achado da auditoria (falsos verdes) vai para Sócrates/SLOs, não ao Tártaro
    texto = f"{acao}: {erro or row.get('target') or 'sem detalhe'}"
    from . import tartaro
    categoria = _CATEGORIA.get(acao) or tartaro.classificar_erro(texto, modulo, acao)[0]
    return {"origem": modulo, "agente": _DONO.get(modulo, modulo), "app": row.get("app"), "acao_origem": acao,
            # números mudam a cada vez: sem eles o mesmo erro soma ocorrências em vez de virar linha nova
            "erro_bruto": re.sub(r"\d+([.,]\d+)?", "#", texto), "motivo": texto, "categoria_erro": categoria,
            "task_id": row.get("ref") if modulo == "ai" else None, "capturar_infra": False}


def list_events(app: Optional[str] = None, module: Optional[str] = None, target: Optional[str] = None,
                since: Optional[float] = None, limit: int = 100, *,
                status: Optional[str] = None, q: Optional[str] = None,
                ocultar_ruido: bool = False) -> list[dict]:
    where, params = [], []
    for col, val in (("app", app), ("module", module), ("target", target)):
        if val:
            where.append(f"{col}=?")
            params.append(val)
    if since:
        where.append("ts>=?")
        params.append(since)
    if status:
        st = status.strip().lower()
        if st in ("erro", "error", "erros", "falha"):
            where.append("status IN ('erro','error','failed')")
        elif st == "ok":
            where.append("status IN ('ok','completed')")
        else:
            where.append("status=?")
            params.append(st)
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        where.append("(LOWER(COALESCE(module,'')) LIKE ? OR LOWER(COALESCE(app,'')) LIKE ? "
                     "OR LOWER(COALESCE(action,'')) LIKE ? OR LOWER(COALESCE(target,'')) LIKE ? "
                     "OR LOWER(COALESCE(kind,'')) LIKE ? OR LOWER(COALESCE(error,'')) LIKE ?)")
        params.extend([like] * 6)
    if ocultar_ruido:
        where.append("NOT (module='catalog' AND action='om_write' AND status='ok')")
    sql = "SELECT * FROM audit_events"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(max(1, min(int(limit), 2000)))
    return db.query(sql, params)


def resumo_janela(horas: int = 24, agora: Optional[float] = None) -> dict:
    """Resumo agregado da trilha de auditoria nas últimas N horas (para Auditoria e Nêmesis)."""
    now = time.time() if agora is None else float(agora)
    corte = now - max(1, int(horas)) * 3600
    rows = db.query("SELECT status, COUNT(*) n FROM audit_events WHERE ts >= ? GROUP BY status", (corte,))
    por_st = {str(r["status"]): int(r["n"] or 0) for r in rows}
    total = sum(por_st.values())
    erros = por_st.get("erro", 0) + por_st.get("error", 0) + por_st.get("failed", 0)
    # model_delete_denied é proteção funcionando (como já documentado em ficha_do_tartaro), não falha de acesso/auth
    negados_prot = int((db.one(
        "SELECT COUNT(*) AS n FROM audit_events WHERE ts >= ? AND status='denied' AND action='model_delete_denied'",
        (corte,),
    ) or {}).get("n") or 0)
    negados = max(0, por_st.get("denied", 0) - negados_prot)
    ok_n = por_st.get("ok", 0) + por_st.get("completed", 0)
    # Latência média ponderada de serviços/API (exclui `module='ai'` e wrappers HTTP síncronos bloqueantes de IA/disco/memória)
    r_lat = db.one(
        "SELECT AVG(latency_ms) AS lat FROM audit_events "
        "WHERE ts >= ? AND latency_ms IS NOT NULL AND COALESCE(module, '') != 'ai' "
        "AND NOT (COALESCE(module, '') = 'http' AND ("
        "COALESCE(action, '') LIKE 'POST /v1/ai/%' "
        "OR COALESCE(action, '') LIKE 'POST /v1/disk/%' "
        "OR COALESCE(action, '') LIKE 'POST /v1/mem/%'))",
        (corte,),
    )
    r_lat_ai = db.one(
        "SELECT AVG(latency_ms) AS lat FROM audit_events WHERE ts >= ? AND latency_ms IS NOT NULL AND module = 'ai'",
        (corte,),
    )
    lat_ms = round(float(r_lat["lat"]), 1) if (r_lat and r_lat.get("lat") is not None) else 0.0
    lat_ai_ms = round(float(r_lat_ai["lat"]), 1) if (r_lat_ai and r_lat_ai.get("lat") is not None) else 0.0
    por_mod = db.query(
        "SELECT module, COUNT(*) n, "
        "SUM(CASE WHEN status IN ('erro','error','failed') THEN 1 ELSE 0 END) AS erros, "
        "SUM(CASE WHEN status='denied' AND COALESCE(action,'') != 'model_delete_denied' THEN 1 ELSE 0 END) AS negados "
        "FROM audit_events WHERE ts >= ? GROUP BY module ORDER BY n DESC LIMIT 15",
        (corte,),
    )
    top_erros = db.query(
        "SELECT module, action, status, COUNT(*) n FROM audit_events "
        "WHERE ts >= ? AND status IN ('erro','error','failed','denied') "
        "AND COALESCE(action, '') != 'model_delete_denied' "
        "GROUP BY module, action, status ORDER BY n DESC LIMIT 10",
        (corte,),
    )
    ultimos_erros = db.query(
        "SELECT ts, module, app, action, target, status, error, latency_ms FROM audit_events "
        "WHERE ts >= ? AND status IN ('erro','error','failed','denied') "
        "AND COALESCE(action, '') != 'model_delete_denied' "
        "ORDER BY id DESC LIMIT 15",
        (corte,),
    )
    return {
        "horas": int(horas),
        "total": total,
        "ok": ok_n,
        "erros": erros,
        "negados": negados,
        "negados_protecao": negados_prot,
        "taxa_erro_pct": round(erros / total * 100, 1) if total else 0.0,
        "latencia_media_ms": lat_ms,
        "latencia_ai_ms": lat_ai_ms,
        "por_modulo": por_mod,
        "top_erros": top_erros,
        "ultimos_erros": ultimos_erros,
    }


def purge_old() -> int:
    """Retenção: auditoria antiga, ids vistos/enviados, cache de mídia, idempotência e corpos de webhook."""
    t = time.time()
    cur = db.execute("DELETE FROM audit_events WHERE ts<?", (t - config.AUDIT_RETENTION_DAYS * 86400,))
    db.execute("DELETE FROM wa_seen_ids WHERE ts<?", (t - 7 * 86400,))
    db.execute("DELETE FROM wa_sent_ids WHERE ts<?", (t - 7 * 86400,))
    db.execute("DELETE FROM wa_media_cache WHERE ts<?", (t - 86400,))
    db.execute("DELETE FROM idempotency WHERE ts<?", (t - 86400,))
    db.execute("UPDATE webhook_queue SET body=NULL WHERE status IN ('dead','dropped') AND updated_at<?",
               (t - 7 * 86400,))
    db.execute("DELETE FROM webhook_queue WHERE status='delivered' AND updated_at<?", (t - 30 * 86400,))
    db.execute(
        "DELETE FROM ai_task_io WHERE gravado_em < ? "
        "AND NOT EXISTS (SELECT 1 FROM ai_tasks t WHERE t.task_id = ai_task_io.task_id AND t.status IN ('queued','running'))",
        (t - config.AI_IO_RETENTION_DAYS * 86400,),
    )
    return cur.rowcount


def idem_get(app: str, client_ref: Optional[str]) -> Any:
    if not client_ref:
        return None
    r = db.one("SELECT result, ts FROM idempotency WHERE app=? AND client_ref=?", (app, client_ref))
    if r and time.time() - r["ts"] < 86400:
        return json.loads(r["result"])
    return None


def idem_put(app: str, client_ref: Optional[str], result: Any) -> None:
    if not client_ref:
        return
    db.execute("INSERT OR REPLACE INTO idempotency(app,client_ref,result,ts) VALUES(?,?,?,?)",
               (app, client_ref, json.dumps(result, ensure_ascii=False, default=str), time.time()))
