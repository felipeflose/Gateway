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
TIMEOUTS_QUARENTENA_24H = int(os.environ.get("PROMETEU_TIMEOUTS_QUARENTENA", "3"))
KV_ESCOLHA = "prometeu_escolha"

# Modelos adequados para raciocínio/código estruturado dos Guardiões e Semideuses no Mac 16 GB
_EXCLUIR_GUARDIAO = ("embed", "vl", "whisper", "135m", "0.5b", "1.3b", "1.7b", "2b")
_BONUS_FAMILIA = (
    ("qwen2.5-coder:7b", 12.0),   # melhor equilíbrio qualidade × RAM (4,4 GB) nos 16 GB
    ("qwen2.5-coder:14b", 10.0),  # excelente se sem timeouts/swap
    ("qwen2.5-coder:3b", 6.0),
    ("phi4:14b", 5.0),
    ("qwen2.5:7b", 7.0),
    ("gemma2:9b", 6.0),
)

_lock = threading.Lock()
_worker: threading.Thread | None = None


def _instalados_ollama() -> list[str]:
    return atlas._modelos_instalados_fila()


def _eh_candidato_guardiao(nome: str) -> bool:
    low = (nome or "").lower()
    if not low:
        return False
    return not any(tok in low for tok in _EXCLUIR_GUARDIAO)


def coletar_saude(agora: float | None = None, instalados_override: list[str] | None = None) -> dict:
    now = time.time() if agora is None else float(agora)
    desde_7d = now - 7 * 86400
    desde_24h = now - 86400
    rows = db.query(
        "SELECT model, count(*) total, "
        "sum(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) ok, "
        "sum(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) falhas, "
        "avg(CASE WHEN status = 'completed' THEN duration_s END) dur_ok_s, "
        "avg(duration_s) dur_s "
        "FROM ai_tasks WHERE created_at >= ? GROUP BY model ORDER BY total DESC LIMIT 30",
        (desde_7d,),
    )
    rows_24h = db.query(
        "SELECT model, status, error FROM ai_tasks WHERE created_at >= ?",
        (desde_24h,),
    )
    timeouts_24h: dict[str, int] = {}
    falhas_24h: dict[str, int] = {}
    ok_24h: dict[str, int] = {}
    for r in rows_24h:
        m = str(r.get("model") or "")
        st = str(r.get("status") or "")
        err = str(r.get("error") or "").lower()
        if st == "completed":
            ok_24h[m] = ok_24h.get(m, 0) + 1
        elif st == "failed":
            falhas_24h[m] = falhas_24h.get(m, 0) + 1
            if "timed out" in err or "timeout" in err or "llama-server" in err:
                timeouts_24h[m] = timeouts_24h.get(m, 0) + 1

    ranking: list[dict] = []
    fracos: list[dict] = []
    quarentena: list[dict] = []
    por_modelo: dict[str, dict] = {}

    for r in rows:
        modelo = str(r["model"] or "")
        tot = int(r["total"] or 0)
        ok = int(r["ok"] or 0)
        falhas = int(r["falhas"] or 0)
        denom = ok + falhas
        taxa = round(ok / denom * 100, 1) if denom else 100.0
        dur_ok = round(float(r["dur_ok_s"] or r["dur_s"] or 0), 1)
        to24 = timeouts_24h.get(modelo, 0)
        f24 = falhas_24h.get(modelo, 0)
        o24 = ok_24h.get(modelo, 0)

        # Score de eficiência nos 16 GB: taxa de acerto - penalidade forte por timeouts/swap e lentidão
        bonus = next((b for pref, b in _BONUS_FAMILIA if modelo.startswith(pref)), 0.0)
        penal_to = min(60.0, to24 * 12.0)
        penal_lat = min(20.0, max(0.0, (dur_ok - 45.0) / 10.0))
        score = round(max(0.0, taxa + bonus - penal_to - penal_lat), 1)

        item = {
            "model": modelo,
            "total": tot,
            "ok": ok,
            "falhas": falhas,
            "taxa_ok_pct": taxa,
            "duracao_media_s": dur_ok,
            "timeouts_24h": to24,
            "ok_24h": o24,
            "falhas_24h": f24,
            "score_16gb": score,
            "em_quarentena": to24 >= TIMEOUTS_QUARENTENA_24H or (denom >= MIN_AMOSTRA and taxa < 50.0),
        }
        ranking.append(item)
        por_modelo[modelo] = item
        if denom >= MIN_AMOSTRA and taxa < 50.0:
            fracos.append(item)
        if to24 >= TIMEOUTS_QUARENTENA_24H:
            quarentena.append(item)

    instalados = _instalados_ollama() if instalados_override is None else list(instalados_override)
    candidatos = [m for m in instalados if _eh_candidato_guardiao(m)]

    # Monta pontuação para todos os candidatos instalados (mesmo sem histórico recente)
    melhor_item = None
    melhores_ord: list[dict] = []
    for m in candidatos:
        if m in por_modelo:
            it = dict(por_modelo[m])
        else:
            bonus = next((b for pref, b in _BONUS_FAMILIA if m.startswith(pref)), 0.0)
            it = {
                "model": m, "total": 0, "ok": 0, "falhas": 0, "taxa_ok_pct": 100.0,
                "duracao_media_s": 0.0, "timeouts_24h": 0, "ok_24h": 0, "falhas_24h": 0,
                "score_16gb": round(80.0 + bonus, 1), "em_quarentena": False,
            }
        melhores_ord.append(it)

    melhores_ord.sort(key=lambda x: (1 if x["em_quarentena"] else 0, -x["score_16gb"]))
    if melhores_ord:
        melhor_item = melhores_ord[0]

    escolha_atual = db.kv_get(KV_ESCOLHA) or {}
    return {
        "modelos_ativos_7d": len(ranking),
        "modelos_fracos": len(fracos),
        "modelos_quarentena": len(quarentena),
        "fracos": fracos,
        "quarentena": quarentena,
        "ranking": ranking[:12],
        "candidatos_guardiao": melhores_ord[:8],
        "recomendado_guardiao": melhor_item["model"] if melhor_item else escolha_atual.get("modelo_guardioes"),
        "escolha_atual": escolha_atual,
        "quando": now,
    }


def modelo_recomendado(instalados: list[str] | None = None) -> str | None:
    """Retorna o modelo titular escolhido pelo Prometeu (validando se ainda está instalado)."""
    esc = db.kv_get(KV_ESCOLHA) or {}
    m = str(esc.get("modelo_guardioes") or "").strip()
    if not m:
        return None
    if instalados is not None and m not in instalados:
        return None
    return m


def calibrar_modelo_titular(saude: dict, now: float) -> dict | None:
    """Prometeu promove o melhor modelo estável para os 16 GB e coloca modelos com timeout recorrente em quarentena."""
    cands = list(saude.get("candidatos_guardiao") or [])
    if not cands:
        return None
    escolhido = cands[0]
    ant = db.kv_get(KV_ESCOLHA) or {}
    modelo_novo = escolhido["model"]
    quarentena_nomes = [x["model"] for x in cands if x.get("em_quarentena")]
    motivo = (
        f"Score 16GB={escolhido['score_16gb']} (ok={escolhido['taxa_ok_pct']}%, timeouts 24h={escolhido['timeouts_24h']}, lat={escolhido['duracao_media_s']}s)"
        + (f"; em quarentena por timeout/falha: {', '.join(quarentena_nomes)}" if quarentena_nomes else "")
    )
    nova_esc = {
        "modelo_guardioes": modelo_novo,
        "score_16gb": escolhido["score_16gb"],
        "quarentena": quarentena_nomes,
        "motivo": motivo,
        "todos_em_quarentena": bool(escolhido.get("em_quarentena")),
        "atualizado_em": now,
    }
    db.kv_set(KV_ESCOLHA, nova_esc)
    return {
        "trocou": ant.get("modelo_guardioes") != modelo_novo,
        "anterior": ant.get("modelo_guardioes"),
        "novo": modelo_novo,
        "motivo": motivo,
        "todos_em_quarentena": bool(escolhido.get("em_quarentena")),
    }


def rodar_ciclo(*, agora: float | None = None, instalados_override: list[str] | None = None) -> dict:
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "prometeu já está em ronda"}
    now = time.time() if agora is None else float(agora)
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "analisando", "modelos", "Medindo performance 7d, timeouts 24h e score 16 GB...")
        saude = coletar_saude(agora=now, instalados_override=instalados_override)
        acoes: list[dict] = []

        # 1. AUTOCURA PRINCIPAL: Prometeu escolhe ativamente o modelo titular dos guardiões nos 16 GB
        cal = calibrar_modelo_titular(saude, now)
        if cal and cal["trocou"]:
            acoes.append(panteao.registrar_acao(
                agente=AGENTE,
                tipo="troca_modelo_padrao",
                alvo=cal["novo"],
                severidade="media",
                detalhe=f"Anterior: {cal['anterior'] or 'padrão fixo'} → Novo titular: {cal['novo']}",
                acao_tomada=f"Prometeu definiu {cal['novo']} como modelo titular ({cal['motivo']})",
                modelo=cal["novo"],
                status="autocura",
            ))

        # 2. Quarentena por timeouts recorrentes (swap/llama-server nos 16 GB)
        for qm in saude["quarentena"]:
            modelo = qm["model"]
            sdlc_perfil.avisar(
                modelo,
                f"Prometeu: {qm['timeouts_24h']} timeouts em 24h (pressão de RAM nos 16 GB); preferir modelo mais leve ou menor num_ctx",
                f"prometeu_timeout_24h_{qm['timeouts_24h']}",
            )
            acoes.append(panteao.registrar_acao(
                agente=AGENTE,
                tipo="quarentena_timeout",
                alvo=modelo,
                severidade="alta",
                detalhe=f"{modelo} teve {qm['timeouts_24h']} timeouts em 24h (lat ok={qm['duracao_media_s']}s)",
                acao_tomada=f"Rebaixado para quarentena; titular ativo agora é {(cal or {}).get('novo') or 'alternativo'}",
                modelo=modelo,
                status="autocura",
            ))

        # 3. Modelos abaixo de 50% de acerto -> reforça perfil e delega revisão da escada para 🧠 Métis (N2)
        for m in saude["fracos"]:
            modelo = m["model"]
            taxa = m["taxa_ok_pct"]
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

        # 4. Se TODOS os modelos candidatos estiverem em quarentena -> delega para 🧠 Métis
        if cal and cal.get("todos_em_quarentena"):
            d = atlas.criar_delegacao(
                alvo="prometeu:todos_modelos_instaveis",
                titulo="Todos os modelos locais instalados estão em quarentena por timeout/falha",
                acao_pedida=f"Nenhum modelo de código estável disponível nos 16 GB ({cal['motivo']}). Avaliar troca/instalação de modelo leve.",
                contexto=json.dumps(saude.get("candidatos_guardiao") or [], ensure_ascii=False)[:1400],
                prioridade="critica",
                arquivos_sugeridos="gateway/prometeu.py, gateway/sdlc_laco.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="sem_modelo_estavel", alvo="modelos", severidade="critica",
                    detalhe=cal["motivo"], acao_tomada=f"Delegado para 🧠 Métis ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))

        fim = time.time()
        titular = (cal or {}).get("novo") or saude.get("recomendado_guardiao") or "-"
        resumo = f"Titular: {titular} · {saude['modelos_ativos_7d']} modelos · {saude['modelos_quarentena']} quarentena · {saude['modelos_fracos']} <50%"
        panteao.marcar_passo(AGENTE, "vigiando", titular, resumo)
        return {"ok": True, "saude": saude, "calibracao": cal, "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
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


def slos_agente(saude: dict | None = None) -> dict:
    """4 métricas (SLOs) sob responsabilidade de Prometeu (Qualidade e estabilidade dos modelos locais)."""
    s = saude or coletar_saude()
    cands = list(s.get("candidatos_guardiao") or [])
    titular_nome = (s.get("escolha_atual") or {}).get("modelo_guardioes") or s.get("recomendado_guardiao")
    tit = next((c for c in cands if c.get("model") == titular_nome), cands[0] if cands else None)
    acerto_tit = float(tit.get("taxa_ok_pct") if tit else 100.0)
    to_tit = int(tit.get("timeouts_24h") if tit else 0)
    quar = int(s.get("modelos_quarentena") or 0)
    fracos = int(s.get("modelos_fracos") or 0)
    slos = [
        panteao.slo("acerto_titular", "Acerto do Titular (7d)", acerto_tit, "%", ">= 85%",
                    acerto_tit >= 85.0, critica=(acerto_tit < 65.0), detalhe=f"titular={titular_nome or '-'}"),
        panteao.slo("timeouts_titular", "Timeouts do Titular (24h)", to_tit, "", "= 0",
                    to_tit == 0, critica=(to_tit >= TIMEOUTS_QUARENTENA_24H), detalhe="swap/llama-server"),
        panteao.slo("modelos_quarentena", "Modelos em Quarentena", quar, "", "<= 1",
                    quar <= 1, critica=(quar >= 3), detalhe="rebaixados por timeout"),
        panteao.slo("modelos_fracos", "Modelos < 50%", fracos, "", "= 0",
                    fracos == 0, critica=(fracos >= 2), detalhe="abaixo do mínimo SDLC"),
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
