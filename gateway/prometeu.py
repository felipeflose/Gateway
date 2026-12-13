"""Prometeu — Portador do Fogo dos Modelos Locais e Escada de IA (parceiro N2: 🧠 Métis).

Autonomia:
  - Analisa desempenho real dos modelos locais nos últimos 7 dias (`ai_tasks` + `sdlc_partes`).
  - Detecta modelos com taxa de aprovação abaixo de 50% (regra de `ESTEIRA_SDLC.md`: modelo fraco sai do time).
  - Autocura: grava alertas de calibração no perfil do modelo (`sdlc_perfil`) e registra ranking atualizado.
  - Delega para 🧠 Métis (N2) quando a escada de modelos (`sdlc_laco.NIVEIS`) ou tetos de contexto precisam de ajuste.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable

from . import atlas, db, panteao, sdlc_perfil

log = logging.getLogger("gateway.prometeu")

AGENTE = "prometeu"
INTERVALO_PADRAO = int(os.environ.get("PROMETEU_INTERVALO", "3600"))  # 1h
MIN_AMOSTRA = 5

_lock = threading.Lock()
_worker: threading.Thread | None = None


def coletar_saude(agora: float | None = None) -> dict:
    now = time.time() if agora is None else float(agora)
    desde = now - 7 * 86400
    rows = db.query(
        "SELECT model, count(*) total, "
        "sum(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) ok, "
        "sum(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) falhas, "
        "avg(duration_s) dur_s "
        "FROM ai_tasks WHERE created_at >= ? GROUP BY model ORDER BY total DESC LIMIT 20",
        (desde,),
    )
    ranking: list[dict] = []
    fracos: list[dict] = []
    for r in rows:
        tot = int(r["total"] or 0)
        ok = int(r["ok"] or 0)
        falhas = int(r["falhas"] or 0)
        denom = ok + falhas
        taxa = round(ok / denom * 100, 1) if denom else 100.0
        item = {"model": r["model"], "total": tot, "ok": ok, "falhas": falhas, "taxa_ok_pct": taxa,
                "duracao_media_s": round(float(r["dur_s"] or 0), 1)}
        ranking.append(item)
        if denom >= MIN_AMOSTRA and taxa < 50.0:
            fracos.append(item)

    return {
        "modelos_ativos_7d": len(ranking),
        "modelos_fracos": len(fracos),
        "fracos": fracos,
        "ranking": ranking[:10],
        "quando": now,
    }


def rodar_ciclo(*, agora: float | None = None) -> dict:
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "prometeu já está em ronda"}
    now = time.time() if agora is None else float(agora)
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "analisando", "modelos", "Medindo performance 7d dos modelos locais...")
        saude = coletar_saude(agora=now)
        acoes: list[dict] = []

        for m in saude["fracos"]:
            modelo = m["model"]
            taxa = m["taxa_ok_pct"]
            # Autocura: grava alerta no perfil para o prompt evitar erros conhecidos
            sdlc_perfil.avisar(
                modelo,
                f"Prometeu: taxa de acerto em {taxa}% nos últimos 7d ({m['ok']}/{m['ok'] + m['falhas']}); seguir formato estrito",
                f"prometeu_7d_{taxa}pct",
            )
            acoes.append(panteao.registrar_acao(
                agente=AGENTE, tipo="calibracao_perfil", alvo=modelo, severidade="media",
                detalhe=f"Taxa 7d={taxa}% ({m['ok']} ok / {m['falhas']} falhas)",
                acao_tomada=f"Perfil de {modelo} reforçado automaticamente em sdlc_perfil",
                modelo=modelo, status="autocura",
            ))
            # Delega revisão da escada para 🧠 Métis (N2)
            d = atlas.criar_delegacao(
                alvo=f"prometeu:{modelo}",
                titulo=f"Modelo {modelo} abaixo de 50% ({taxa}% em 7 dias)",
                acao_pedida=f"Avaliar substituição/rebaixamento de {modelo} na escada (sdlc_laco.NIVEIS) ou causa das {m['falhas']} falhas.",
                contexto=json.dumps(m, ensure_ascii=False),
                prioridade="alta" if taxa < 30 else "media",
                arquivos_sugeridos="gateway/sdlc_laco.py, gateway/ai_queue.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="modelo_fraco", alvo=modelo, severidade="alta",
                    detalhe=f"{modelo} com {taxa}% de sucesso em 7d",
                    acao_tomada=f"Delegado para 🧠 Métis ({d['delegacao_id']})",
                    modelo=modelo, delegacao_id=d["delegacao_id"], status="delegado",
                ))

        fim = time.time()
        resumo = f"{saude['modelos_ativos_7d']} modelos medidos · {saude['modelos_fracos']} abaixo de 50%"
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {"ok": True, "saude": saude, "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    panteao.marcar_passo(AGENTE, "fila_ia", "modelos", "Consultando LLM local (P4) para calibração dos modelos...")
    saude = coletar_saude()
    prompt = (
        "Você é Prometeu, estrategista de modelos locais num Mac Mini de 16 GB. Sua parceira N2 é Métis.\n"
        "Analise o ranking 7d abaixo e responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"RANKING 7D:\n{json.dumps(saude, ensure_ascii=False)[:3000]}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "calibração de modelos locais")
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
            alvo="prometeu:escada", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="media", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="modelos", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Análise de modelos gerada via LLM",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Calibração de modelos concluída")
    return {"ok": True, **diag}


def estado_completo() -> dict:
    return panteao.estado_agente_generico(AGENTE, _worker, extra={"saude": coletar_saude()})


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(60)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Prometeu erro na ronda: %s", e, exc_info=True)
            time.sleep(max(300, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="prometeu-agente", daemon=True)
    _worker.start()
    return _worker
