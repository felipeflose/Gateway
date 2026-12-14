"""Nêmesis — Deusa do Equilíbrio e Guardiã da Auditoria e Conformidade (parceira N2: 🔮 Dike).

Autonomia:
  - Vigia `audit_events` nas últimas 24h: taxa de erros, acessos negados (`denied`), latência alta e eventos expirados (>30 dias).
  - Cuida de 4 SLOs: Taxa de Erro 24h, Acessos Negados 24h, Latência Média Auditada e Retenção Limpa.
  - Autocura N1: expurga automaticamente registros de auditoria expirados (`audit.purge_old()`).
  - Só delega para 🔮 Dike (N2) quando há anomalia persistente de erros (>15%) ou pico de acessos negados (>25).
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable

from . import atlas, audit, db, panteao

log = logging.getLogger("gateway.nemesis")

AGENTE = "nemesis"
INTERVALO_PADRAO = int(os.environ.get("NEMESIS_INTERVALO", "900"))  # 15 min
RETENCAO_DIAS = int(os.environ.get("AUDIT_RETENTION_DAYS", "30"))

_lock = threading.Lock()
_worker: threading.Thread | None = None


def coletar_saude(agora: float | None = None) -> dict:
    """Analisa os eventos de auditoria das últimas 24h e eventos vencidos para expurgo."""
    now = time.time() if agora is None else float(agora)
    corte_24h = now - 86400
    corte_exp = now - RETENCAO_DIAS * 86400

    rows = db.query("SELECT status, COUNT(*) n, AVG(latency_ms) lat FROM audit_events WHERE ts >= ? GROUP BY status", (corte_24h,))
    por_st = {str(r["status"]): int(r["n"] or 0) for r in rows}
    total_24h = sum(por_st.values())
    erros_24h = por_st.get("erro", 0) + por_st.get("error", 0)
    negados_24h = por_st.get("denied", 0)
    taxa_erro = round(erros_24h / total_24h * 100, 1) if total_24h else 0.0
    lats = [float(r["lat"]) for r in rows if r.get("lat") is not None]
    lat_ms = round(sum(lats) / len(lats), 1) if lats else 0.0

    exp_row = db.one("SELECT COUNT(*) AS n FROM audit_events WHERE ts < ?", (corte_exp,))
    expirados = int((exp_row or {}).get("n") or 0)

    top_erros = db.query(
        "SELECT module, action, COUNT(*) n FROM audit_events WHERE ts >= ? AND status IN ('erro','error') "
        "GROUP BY module, action ORDER BY n DESC LIMIT 5",
        (corte_24h,),
    )
    return {
        "total_24h": total_24h,
        "erros_24h": erros_24h,
        "negados_24h": negados_24h,
        "taxa_erro_24h_pct": taxa_erro,
        "latencia_media_ms": lat_ms,
        "expirados_30d": expirados,
        "top_erros": top_erros,
        "quando": now,
    }


def slos_agente(saude: dict | None = None) -> dict:
    """4 métricas (SLOs) sob responsabilidade de Nêmesis (Auditoria & Conformidade)."""
    s = saude or coletar_saude()
    tot = int(s.get("total_24h") or 0)
    taxa_e = float(s.get("taxa_erro_24h_pct") or 0.0)
    neg = int(s.get("negados_24h") or 0)
    lat = float(s.get("latencia_media_ms") or 0.0)
    exp = int(s.get("expirados_30d") or 0)
    slos = [
        panteao.slo("taxa_erro_audit", "Taxa de Erro (24h)", taxa_e, "%", "<= 5%",
                    taxa_e <= 5.0 or tot < 10, critica=(tot >= 20 and taxa_e > 15.0),
                    detalhe=f"{s.get('erros_24h', 0)}/{tot} eventos"),
        panteao.slo("acessos_negados", "Acessos Negados (24h)", neg, "", "<= 10",
                    neg <= 10, critica=(neg > 25), detalhe="status=denied"),
        panteao.slo("latencia_audit", "Latência Média Audit", lat, " ms", "<= 2000 ms",
                    lat <= 2000.0, critica=(lat > 5000.0), detalhe="média 24h"),
        panteao.slo("retencao_audit", "Retenção Limpa (>30d)", exp, " venc.", "= 0",
                    exp == 0, critica=False, detalhe=f"janela {RETENCAO_DIAS}d"),
    ]
    return panteao.avaliar_slos(slos)


def rodar_ciclo(*, agora: float | None = None, purge_fn: Callable[[], None] | None = None) -> dict:
    """Patrulha auditoria: expurga logs vencidos (autocura N1) e delega picos anômalos a 🔮 Dike (N2)."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "nêmesis já está em ronda"}
    now = time.time() if agora is None else float(agora)
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "varrendo", "auditoria", "Auditando eventos 24h, acessos negados e retenção...")
        saude = coletar_saude(agora=now)
        acoes: list[dict] = []

        # 1. Autocura N1: expurgo de eventos vencidos (>30 dias)
        if saude["expirados_30d"] > 0:
            try:
                (purge_fn or audit.purge_old)()
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="expurgo_auditoria", alvo="audit_events", severidade="baixa",
                    detalhe=f"{saude['expirados_30d']} evento(s) acima da retenção de {RETENCAO_DIAS}d",
                    acao_tomada=f"Autocura N1: expurgou {saude['expirados_30d']} evento(s) expirados",
                    status="autocura",
                ))
            except Exception as e:
                log.warning("Nêmesis erro ao expurgar auditoria: %s", e)

        # 2. Pico de acessos negados -> delega para 🔮 Dike (N2)
        if saude["negados_24h"] > 25:
            d = atlas.criar_delegacao(
                alvo="nemesis:acessos_negados",
                titulo=f"Pico de {saude['negados_24h']} acessos negados em 24h na auditoria",
                acao_pedida="Investigar tokens inválidos, apps com credencial expirada ou tentativas indevidas em audit_events.",
                contexto=json.dumps(saude, ensure_ascii=False)[:1400],
                prioridade="alta",
                arquivos_sugeridos="gateway/auth.py, gateway/audit.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="pico_negados", alvo="auth", severidade="alta",
                    detalhe=f"{saude['negados_24h']} eventos denied em 24h",
                    acao_tomada=f"Delegado para 🔮 Dike ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))

        # 3. Taxa alta de erros na auditoria -> delega para 🔮 Dike (N2)
        if saude["total_24h"] >= 20 and saude["taxa_erro_24h_pct"] > 15.0:
            resumo_e = ", ".join(f"{x['module']}.{x['action']}({x['n']}x)" for x in saude["top_erros"])
            d = atlas.criar_delegacao(
                alvo="nemesis:taxa_erro",
                titulo=f"Taxa de erro na auditoria em {saude['taxa_erro_24h_pct']}% ({saude['erros_24h']}/{saude['total_24h']})",
                acao_pedida=f"Investigar fontes principais de erro nas últimas 24h: {resumo_e or 'ver audit_events'}.",
                contexto=json.dumps(saude, ensure_ascii=False)[:1400],
                prioridade="alta",
                arquivos_sugeridos="gateway/audit.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="anomalia_erros", alvo="audit_events", severidade="alta",
                    detalhe=resumo_e[:300] or f"{saude['taxa_erro_24h_pct']}% erros",
                    acao_tomada=f"Delegado para 🔮 Dike ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))

        saude_pos = coletar_saude(agora=now)
        av = slos_agente(saude_pos)
        fim = time.time()
        resumo = f"{saude_pos['total_24h']} eventos 24h · erro {saude_pos['taxa_erro_24h_pct']}% · metas {av['nota_slos_pct']}%"
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {"ok": True, "saude": saude_pos, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"], "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    panteao.marcar_passo(AGENTE, "fila_ia", "auditoria", "Consultando LLM local (P3) sobre tendências de auditoria...")
    saude = coletar_saude()
    prompt = (
        "Você é Nêmesis, Deusa do Equilíbrio e guardiã da Auditoria no Gateway. Sua parceira N2 é Dike.\n"
        "Analise os metadados de auditoria abaixo e responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"AUDITORIA 24H:\n{json.dumps(saude, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "análise de auditoria")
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
            alvo="nemesis:auditoria", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="media", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="auditoria", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Diagnóstico de auditoria gerado via LLM",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Diagnóstico de auditoria concluído")
    return {"ok": True, **diag}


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
        time.sleep(70)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Nêmesis erro na ronda: %s", e, exc_info=True)
            time.sleep(max(120, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="nemesis-agente", daemon=True)
    _worker.start()
    return _worker
