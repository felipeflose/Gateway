"""Hermes — Mensageiro das Apps, WhatsApp e Webhooks (parceiro N2: ☀️ Apolo).

Autonomia:
  - Vigia `wa_outbox` (mensagens presas, incertas ou mortas) e `webhook_queue` (entregas falhas/atrasadas).
  - Testa o pulso das apps registradas (processos `launchd` e status do bridge WhatsApp).
  - Autocura: reenfileira envios recuperáveis (`status='incerto'` ou atrasados) em `wa_outbox` e `webhook_queue`.
  - Delega para ☀️ Apolo (N2) quando há mensagens mortas, webhooks quebrados recorrentes ou app crítica parada.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable

from . import atlas, db, panteao, procs, registry

log = logging.getLogger("gateway.hermes")

AGENTE = "hermes"
INTERVALO_PADRAO = int(os.environ.get("HERMES_INTERVALO", "180"))  # 3 min

_lock = threading.Lock()
_worker: threading.Thread | None = None


def coletar_saude(agora: float | None = None) -> dict:
    now = time.time() if agora is None else float(agora)
    wa_rows = db.query("SELECT status, count(*) n FROM wa_outbox GROUP BY status")
    wa = {r["status"]: int(r["n"]) for r in wa_rows}
    wh_rows = db.query(
        "SELECT status, count(*) n FROM webhook_queue "
        "WHERE status NOT IN ('failed', 'dead') OR body IS NOT NULL "
        "GROUP BY status"
    )
    wh = {r["status"]: int(r["n"]) for r in wh_rows}

    apps = registry.all_apps()
    online = 0
    paradas: list[str] = []
    for a in apps:
        proclist = (a.get("manifest") or {}).get("processes") or []
        if not proclist:
            continue
        try:
            rodando = any(procs.is_running(p) for p in proclist) if hasattr(procs, "is_running") else True
        except Exception:
            rodando = True
        if rodando:
            online += 1
        else:
            paradas.append(a["name"])

    return {
        "wa_pendentes": wa.get("pendente", 0),
        "wa_incertos": wa.get("incerto", 0),
        "wa_mortos": wa.get("morto", 0),
        "wh_pendentes": wh.get("pending", 0) + wh.get("pendente", 0),
        "wh_falhos": wh.get("failed", 0) + wh.get("dead", 0),
        "apps_online": online,
        "apps_total": online + len(paradas),
        "apps_paradas": paradas,
        "quando": now,
    }


def rodar_ciclo(*, agora: float | None = None) -> dict:
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "hermes já está em ronda"}
    now = time.time() if agora is None else float(agora)
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "varrendo", "mensageria", "Checando WhatsApp outbox, webhooks e pulso das apps...")
        saude = coletar_saude(agora=now)
        acoes: list[dict] = []

        # 1. Autocura: destravar mensagens presas em wa_outbox com next_at antigo (> 5 min) e poucas tentativas
        presas = db.query(
            "SELECT envio_id, app, attempts FROM wa_outbox WHERE status = 'pendente' AND next_at < ? AND attempts < 5 LIMIT 20",
            (now - 300,),
        )
        if presas:
            for p in presas:
                db.execute("UPDATE wa_outbox SET next_at=?, updated_at=? WHERE envio_id=?", (now, now, p["envio_id"]))
            acoes.append(panteao.registrar_acao(
                agente=AGENTE, tipo="outbox_reativado", alvo=f"wa:{len(presas)}", severidade="media",
                detalhe=f"{len(presas)} mensagem(ns) pendente(s) com agendamento vencido",
                acao_tomada=f"Reagendou imediatamente {len(presas)} envio(s) na fila do WhatsApp",
                app=presas[0].get("app"), status="autocura",
            ))

        # 2. Mensagens mortas no WhatsApp -> delega para ☀️ Apolo (N2)
        if saude["wa_mortos"] > 0:
            ex_mortos = db.query("SELECT envio_id, app, last_error FROM wa_outbox WHERE status='morto' ORDER BY updated_at DESC LIMIT 5")
            resumo_m = "; ".join(f"{r['app']}: {r.get('last_error') or '?'}" for r in ex_mortos)
            d = atlas.criar_delegacao(
                alvo="hermes:whatsapp",
                titulo=f"{saude['wa_mortos']} mensagem(ns) morta(s) na fila do WhatsApp",
                acao_pedida=f"Diagnosticar falha permanente no envio WhatsApp e recuperar/descartar fila: {resumo_m}",
                contexto=json.dumps(ex_mortos, ensure_ascii=False),
                prioridade="alta",
                arquivos_sugeridos="gateway/whatsapp.py, whatsapp/src/main.mjs",
                origem=AGENTE,
            )
            acoes.append(panteao.registrar_acao(
                agente=AGENTE, tipo="wa_morto", alvo="whatsapp", severidade="alta",
                detalhe=resumo_m[:300], acao_tomada=f"Delegado para ☀️ Apolo ({d['delegacao_id']})",
                delegacao_id=d["delegacao_id"], status="delegado",
            ))

        # 3. Webhooks falhos: se a app destino voltou online e o erro era transitório de conexão/5xx, reenfileira uma vez
        if saude["wh_falhos"] > 0:
            from . import whatsapp
            paradas_set = set(saude.get("apps_paradas") or [])
            mortos_wh = db.query(
                "SELECT DISTINCT app, last_error FROM webhook_queue WHERE status='dead' AND body IS NOT NULL"
            )
            reenviou = 0
            for w_row in mortos_wh:
                app_w = w_row.get("app")
                err_w = str(w_row.get("last_error") or "").lower()
                transitorio = any(tok in err_w for tok in ("connection refused", "timed out", "timeout", "http 5"))
                if app_w and app_w not in paradas_set and transitorio and not db.kv_get(f"intent_stop:{app_w}"):
                    ult_r = float(db.kv_get(f"hermes_wh_retry:{app_w}") or 0.0)
                    if (now - ult_r) >= 900.0:
                        db.kv_set(f"hermes_wh_retry:{app_w}", now)
                        n_r = whatsapp.retry_dead(app=app_w)
                        if n_r:
                            reenviou += n_r
                            acoes.append(panteao.registrar_acao(
                                agente=AGENTE, tipo="webhook_reenfileirado", alvo=app_w, severidade="media",
                                detalhe=f"{n_r} webhook(s) dead para '{app_w}' online novamente",
                                acao_tomada=f"Autocura Hermes: reenfileirou {n_r} webhook(s) de '{app_w}'",
                                app=app_w, status="autocura",
                            ))
            if reenviou:
                saude = coletar_saude(agora=now)

        if saude["wh_falhos"] > 0:
            d = atlas.criar_delegacao(
                alvo="hermes:webhooks",
                titulo=f"{saude['wh_falhos']} webhook(s) com falha definitiva",
                acao_pedida="Verificar endpoints destino das apps e retentativas em webhook_queue.",
                contexto=json.dumps(saude, ensure_ascii=False),
                prioridade="media",
                arquivos_sugeridos="gateway/whatsapp.py, gateway/main.py",
                origem=AGENTE,
            )
            acoes.append(panteao.registrar_acao(
                agente=AGENTE, tipo="webhook_falho", alvo="webhooks", severidade="media",
                detalhe=f"{saude['wh_falhos']} webhooks falhos",
                acao_tomada=f"Delegado para ☀️ Apolo ({d['delegacao_id']})",
                delegacao_id=d["delegacao_id"], status="delegado",
            ))
        else:
            for r_del in db.query(
                "SELECT delegacao_id FROM atlas_delegacoes WHERE alvo='hermes:webhooks' AND status IN ('pendente','em_andamento')"
            ):
                atlas.atualizar_delegacao(
                    r_del["delegacao_id"],
                    status="concluida",
                    resolucao="Autocura Hermes: todos os webhooks falhos/dead foram entregues ou limpos",
                )

        fim = time.time()
        resumo = f"Outbox: {saude['wa_pendentes']} pend · {saude['wa_mortos']} mortos · {len(acoes)} ação(ões)"
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {"ok": True, "saude": saude, "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    panteao.marcar_passo(AGENTE, "fila_ia", "mensageria", "Consultando LLM local (P3) para diagnóstico de canais...")
    saude = coletar_saude()
    prompt = (
        "Você é Hermes, mensageiro guardião do WhatsApp, webhooks e saúde das apps. Seu parceiro N2 é Apolo.\n"
        "Responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"SAÚDE DOS CANAIS:\n{json.dumps(saude, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "análise de canais e WhatsApp")
    if not resp.get("ok"):
        panteao.marcar_passo(AGENTE, "vigiando", "", f"Falha IA: {resp.get('error', '?')}")
        return {"ok": False, "error": resp.get("error")}
    dados = atlas._extrair_json(resp.get("response", ""))
    if not isinstance(dados, dict):
        dados = {"diagnostico": str(resp.get("response", ""))[:400], "acoes_imediatas": []}
    diag = {"quando": time.time(), "modelo": resp.get("model"), "task_id": resp.get("task_id"),
            "diagnostico": str(dados.get("diagnostico") or "")[:400],
            "acoes_imediatas": [str(x)[:200] for x in (dados.get("acoes_imediatas") or [])[:5]]}
    db.kv_set(f"{AGENTE}_diagnostico", diag)
    did = None
    if dados.get("delegar_n2") and dados.get("tarefa_n2_titulo"):
        d = atlas.criar_delegacao(
            alvo="hermes:canais", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="media", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="mensageria", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Diagnóstico de canais gerado via LLM",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Diagnóstico de canais concluído")
    return {"ok": True, **diag}


def slos_agente(saude: dict | None = None) -> dict:
    """4 métricas (SLOs) sob responsabilidade de Hermes (Apps, WhatsApp e Webhooks)."""
    s = saude or coletar_saude()
    tot = int(s.get("apps_total") or 0)
    on = int(s.get("apps_online") or 0)
    disp = round(on / tot * 100, 1) if tot else 100.0
    mortos = int(s.get("wa_mortos") or 0)
    pend = int(s.get("wa_pendentes") or 0)
    wh_f = int(s.get("wh_falhos") or 0)
    slos = [
        panteao.slo("apps_disponiveis", "Apps Online", disp, "%", "= 100%",
                    disp >= 100.0, critica=(tot > 0 and disp < 50.0), detalhe=f"{on}/{tot} rodando"),
        panteao.slo("wa_mortos", "WhatsApp Mortos", mortos, "", "= 0",
                    mortos == 0, critica=(mortos > 0), detalhe="wa_outbox status=morto"),
        panteao.slo("wa_pendentes", "Outbox Pendente", pend, "", "<= 5",
                    pend <= 5, critica=(pend > 20), detalhe="fila de saída WA"),
        panteao.slo("wh_falhos", "Webhooks Falhos", wh_f, "", "= 0",
                    wh_f == 0, critica=(wh_f >= 3), detalhe="webhook_queue failed/dead"),
    ]
    return panteao.avaliar_slos(slos)


def estado_completo() -> dict:
    s = coletar_saude()
    av = slos_agente(s)
    return panteao.estado_agente_generico(AGENTE, _worker, extra={"saude": s, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"]})


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(45)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Hermes erro na ronda: %s", e, exc_info=True)
            time.sleep(max(60, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="hermes-agente", daemon=True)
    _worker.start()
    return _worker
