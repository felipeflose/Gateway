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

from . import arsenal, atlas, db, panteao, playbooks, sdlc_perfil

log = logging.getLogger("gateway.prometeu")

AGENTE = "prometeu"
INTERVALO_PADRAO = int(os.environ.get("PROMETEU_INTERVALO", "3600"))  # 1h
MIN_AMOSTRA = 5
TIMEOUTS_QUARENTENA_24H = int(os.environ.get("PROMETEU_TIMEOUTS_QUARENTENA", "3"))
KV_ESCOLHA = "prometeu_escolha"
KV_ARMAS_AGENTES = "prometeu_armas_agentes"
KV_ARMAS_OVERRIDES = "prometeu_armas_overrides"

# Perfil tático de Arma ideal por Agente (12 Guardiões + Olimpo + Semideuses) no Mac Mini de 16 GB
_PREF_RAPIDA = ("qwen2.5-coder:7b", "qwen2.5:7b", "qwen2.5-coder:3b", "qwen2.5:3b", "phi4:14b", "qwen2.5-coder:14b")
_PREF_MICRO_KPI = ("qwen2.5:0.5b", "qwen2.5-coder:0.5b", "qwen2.5-coder:1.5b", "qwen2.5:1.5b", "qwen2.5-coder:3b", "qwen2.5:3b", "phi3:3.8b", "qwen2.5-coder:7b", "phi4:14b", "qwen2.5-coder:14b")
_PREF_CODIGO = ("qwen2.5-coder:7b", "qwen2.5-coder:14b", "phi4:14b", "qwen2.5:7b", "qwen2.5-coder:3b")
_PREF_ESTRATEGIA = ("qwen2.5-coder:7b", "phi4:14b", "qwen2.5-coder:14b", "qwen2.5:7b", "qwen2.5-coder:3b")
_PREF_SDD = ("qwen2.5-coder:7b", "qwen2.5:7b", "phi4:14b", "qwen2.5-coder:14b")

# Arsenal-base que o Prometeu mantém instalado de forma 100% autônoma (1 arma por faixa no Mac 16 GB / volume de modelos)
ARSENAL_ESSENCIAL: tuple[tuple[str, str, float], ...] = (
    ("qwen2.5:0.5b", "juiz_kpi", 0.4),
    ("qwen2.5-coder:1.5b", "triagem_json", 1.0),
    ("qwen2.5-coder:7b", "codigo_patch", 4.7),
    ("phi4:14b", "sdd_spec", 9.1),
)
# Candidatos especialistas que o Prometeu testa automaticamente quando uma função ainda não tem arma boa (>= 75% na Arena)
CANDIDATOS_POR_FUNCAO: dict[str, tuple[tuple[str, float], ...]] = {
    "juiz_kpi":     (("qwen2.5:0.5b", 0.4), ("qwen2.5-coder:0.5b", 0.4), ("qwen2.5-coder:1.5b", 1.0), ("qwen2.5:1.5b", 1.0)),
    "triagem_json": (("qwen2.5-coder:1.5b", 1.0), ("qwen2.5:3b", 1.9), ("qwen2.5-coder:7b", 4.7)),
    "codigo_patch": (("qwen2.5-coder:7b", 4.7), ("phi4:14b", 9.1), ("qwen2.5-coder:14b", 9.0)),
    "sdd_spec":     (("qwen2.5-coder:7b", 4.7), ("phi4:14b", 9.1), ("qwen2.5-coder:14b", 9.0)),
    "sql_dados":    (("qwen2.5-coder:7b", 4.7), ("qwen2.5-coder:14b", 9.0), ("phi4:14b", 9.1)),
    "devsecops":    (("qwen2.5-coder:7b", 4.7), ("phi4:14b", 9.1), ("qwen2.5-coder:14b", 9.0)),
}
MAX_TAMANHO_AUTO_INSTALAR_GB = 9.5

PERFIS_ARMAS_AGENTE: dict[str, dict] = {
    "cerbero":    {"funcao": "triagem_json", "missao": "Triagem rápida de fila/RAM",      "faixa_ideal": "3B–7B",  "preferencia": _PREF_RAPIDA,     "num_ctx": 4096, "temperature": 0.1,  "por_que": "Precisa responder em segundos sem pressionar a RAM que protege."},
    "odisseu":    {"funcao": "sdd_spec",     "missao": "Auditoria e reescrita SDD",       "faixa_ideal": "7B–14B", "preferencia": _PREF_SDD,        "num_ctx": 6144, "temperature": 0.15, "por_que": "Precisa escrever especificações SDD rigorosas e nomes exatos de arquivos (phi4:14b é 100% na Arena sdd_spec)."},
    "atlas":      {"funcao": "codigo_patch", "missao": "Diagnóstico de falhas de código", "faixa_ideal": "7B–14B", "preferencia": _PREF_CODIGO,     "num_ctx": 8192, "temperature": 0.15, "por_que": "Lê tracebacks e código da esteira SDLC para achar causa raiz cirúrgica."},
    "hestia":     {"funcao": "triagem_json", "missao": "Análise de SSD e armazenamento",  "faixa_ideal": "3B–7B",  "preferencia": _PREF_RAPIDA,     "num_ctx": 4096, "temperature": 0.1,  "por_que": "Decisões objetivas de limpeza segura e espaço livre."},
    "egide":      {"funcao": "devsecops",    "missao": "Análise DevSecOps / SAST",        "faixa_ideal": "7B–14B", "preferencia": _PREF_ESTRATEGIA, "num_ctx": 8192, "temperature": 0.1,  "por_que": "Precisa distinguir falso positivo de risco real de segurança."},
    "hermes":     {"funcao": "triagem_json", "missao": "Diagnóstico WhatsApp / Webhooks", "faixa_ideal": "3B–7B",  "preferencia": _PREF_RAPIDA,     "num_ctx": 4096, "temperature": 0.1,  "por_que": "Análise enxuta de filas de entrega e códigos HTTP."},
    "prometeu":   {"funcao": "devsecops",    "missao": "Calibração de armas e .md",       "faixa_ideal": "7B–14B", "preferencia": _PREF_ESTRATEGIA, "num_ctx": 8192, "temperature": 0.15, "por_que": "Avalia métricas de modelos e refina playbooks em Markdown."},
    "argos":      {"funcao": "triagem_json", "missao": "Pulso e quedas de apps",          "faixa_ideal": "3B–7B",  "preferencia": _PREF_RAPIDA,     "num_ctx": 4096, "temperature": 0.1,  "por_que": "Triagem leve de logs e processos launchd."},
    "mnemosine":  {"funcao": "triagem_json", "missao": "Catálogo OpenMetadata e FKs",     "faixa_ideal": "3B–7B",  "preferencia": _PREF_RAPIDA,     "num_ctx": 4096, "temperature": 0.1,  "por_que": "Mapeamento estruturado de metadados e linhagem."},
    "caronte":    {"funcao": "triagem_json", "missao": "Barqueiro dos erros",              "faixa_ideal": "3B–7B",  "preferencia": _PREF_RAPIDA,     "num_ctx": 4096, "temperature": 0.1,  "por_que": "Resumir quem deve moeda em JSON curto."},
    "jano":       {"funcao": "triagem_json", "missao": "Porteiro da prod",                 "faixa_ideal": "3B–7B",  "preferencia": _PREF_RAPIDA,     "num_ctx": 4096, "temperature": 0.1,  "por_que": "Explica em poucas linhas por que uma entrega reprovou."},
    "nemesis":    {"funcao": "triagem_json", "missao": "Anomalias no Log Central",        "faixa_ideal": "3B–7B",  "preferencia": _PREF_RAPIDA,     "num_ctx": 4096, "temperature": 0.1,  "por_que": "Sintetiza padrões de erro e acessos negados nas últimas 24h."},
    "arquimedes": {"funcao": "sql_dados",    "missao": "Revisão dos 8 pilares",           "faixa_ideal": "7B–14B", "preferencia": _PREF_ESTRATEGIA, "num_ctx": 8192, "temperature": 0.15, "por_que": "Cruza indicadores de arquitetura para priorizar correções."},
    "demeter":    {"funcao": "sql_dados",    "missao": "SQL, PKs, FKs e PostgreSQL",      "faixa_ideal": "7B–14B", "preferencia": _PREF_CODIGO,     "num_ctx": 8192, "temperature": 0.1,  "por_que": "Exige precisão de esquema relacional e integridade de chaves."},
    "olimpo":     {"funcao": "triagem_json", "missao": "Roteamento Master / OpenBot",     "faixa_ideal": "3B–7B",  "preferencia": _PREF_RAPIDA,     "num_ctx": 4096, "temperature": 0.1,  "por_que": "Interativo com o Felipe — precisa responder rápido em JSON enxuto."},
    "semideus":   {"funcao": "sdd_spec",     "missao": "Chat de produto e card SDD",      "faixa_ideal": "7B–14B", "preferencia": _PREF_CODIGO,     "num_ctx": 8192, "temperature": 0.2,  "por_que": "Traduz ideias vagas em cards SDD claros e analisa erros das apps."},
    "socrates":   {"funcao": "juiz_kpi",     "missao": "Julgar KPI (BOM/ATENCAO/RUIM)",   "faixa_ideal": "0.5B–3B","preferencia": _PREF_MICRO_KPI,  "num_ctx": 2048, "temperature": 0.0,  "por_que": "LLM pequena e ultrarrápida treinada só para julgar se um KPI está bom ou ruim e cobrar o Olimpo sem parar."},
    "iris":       {"funcao": "triagem_json", "missao": "Mensageira Externa (Muse) & Fila Prioritária", "faixa_ideal": "3B–7B", "preferencia": _PREF_RAPIDA, "num_ctx": 4096, "temperature": 0.1, "por_que": "Orquestra fila prioritária no Jira e diagnósticos curtos para reportar ao Felipe no WhatsApp."},
}

# Modelos de visão para quadros/imagens e regras de contexto seguro nos 16 GB
CANDIDATOS_VISAO: tuple[tuple[str, float], ...] = (("qwen2.5vl:7b", 6.0), ("qwen2.5vl:3b", 3.2))
_BONUS_VISAO = (("qwen2.5vl:3b", 8.0), ("qwen2.5vl:7b", 5.0))

# Modelos adequados para raciocínio/código estruturado dos Guardiões e Semideuses no Mac 16 GB
_EXCLUIR_GUARDIAO = ("embed", "vl", "whisper", "135m", "0.5b", "1.3b", "2b")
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


def _eh_modelo_visao(nome: str) -> bool:
    low = (nome or "").lower()
    return any(tok in low for tok in ("vl", "vision", "llava"))


def _ctx_seguro_modelo(model: str, funcao: str, *, pressao_ram: bool = False) -> int:
    low = (model or "").lower()
    if _eh_modelo_visao(low) or funcao == "visao":
        eh_leve = any(tok in low for tok in (":3b", ":2b", ":1.5b", ":0.5b"))
        if not eh_leve:
            return 4096
        return 4096 if pressao_ram else 8192
    if funcao == "juiz_kpi":
        return 2048
    if funcao == "triagem_json":
        return 4096
    if funcao == "sdd_spec":
        return 4096 if (pressao_ram and (":14b" in low or ":12b" in low or "phi4" in low)) else 6144
    if pressao_ram and (":14b" in low or ":12b" in low or "phi4" in low):
        return 4096
    return 8192


def _ram_apertada() -> bool:
    try:
        from . import macmem
        e = macmem.estado()
        return (
            float(e.get("livre_gb") or 8.0) < 5.5
            or float(e.get("swap_gb") or 0.0) >= 2.0
            or int(e.get("nivel") or 0) >= macmem.AVISO
        )
    except Exception:
        return False


def _eh_candidato_guardiao(nome: str) -> bool:
    low = (nome or "").lower()
    if not low:
        return False
    return not any(tok in low for tok in _EXCLUIR_GUARDIAO)


# Falha que não é do modelo: disco, memória, reinício ou pedido que quem chamou montou errado
ERROS_SEM_CULPA_DO_MODELO = (
    "faxina do ssd", "espaço suficiente", "não instalado e o download falhou", "não está no ssd",
    "memória do mac insuficiente", "esperando memória", "gateway reiniciado", "server is shutting down",
    "does not support tools", "does not support chat", "não cabe em", "exceeds the available context", "ssd com ",
)


def sql_culpa_do_modelo() -> str:
    """Condição SQL sobre `ai_tasks.error`: verdadeira quando a falha conta contra o modelo."""
    return " AND ".join(f"LOWER(COALESCE(error, '')) NOT LIKE '%{e}%'" for e in ERROS_SEM_CULPA_DO_MODELO)


def coletar_saude(agora: float | None = None, instalados_override: list[str] | None = None) -> dict:
    now = time.time() if agora is None else float(agora)
    desde_7d = now - 7 * 86400
    desde_24h = now - 86400
    _nao_infra = sql_culpa_do_modelo()
    rows = db.query(
        "SELECT model, count(*) total, "
        "sum(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) ok, "
        "sum(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) falhas, "
        f"sum(CASE WHEN status = 'failed' AND ({_nao_infra}) THEN 1 ELSE 0 END) falhas_modelo, "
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
            if "timed out" in err or "timeout" in err or ("llama-server" in err and "shutting down" not in err):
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
        falhas_mod = int(r.get("falhas_modelo") if r.get("falhas_modelo") is not None else falhas)
        denom = ok + falhas
        denom_mod = ok + falhas_mod
        taxa = round(ok / denom * 100, 1) if denom else 100.0
        taxa_mod = round(ok / denom_mod * 100, 1) if denom_mod else 100.0
        dur_ok = round(float(r["dur_ok_s"] or r["dur_s"] or 0), 1)
        to24 = timeouts_24h.get(modelo, 0)
        f24 = falhas_24h.get(modelo, 0)
        o24 = ok_24h.get(modelo, 0)

        # Score de eficiência nos 16 GB: taxa de acerto (sem falhas de disco/RAM) - penalidade por timeouts e lentidão
        bonus = next((b for pref, b in _BONUS_FAMILIA if modelo.startswith(pref)), 0.0)
        penal_to = min(60.0, to24 * 12.0)
        penal_lat = min(20.0, max(0.0, (dur_ok - 45.0) / 10.0))
        score = round(max(0.0, taxa_mod + bonus - penal_to - penal_lat), 1)

        to_quar = to24 >= TIMEOUTS_QUARENTENA_24H and (o24 == 0 or (to24 / max(1, o24 + f24)) >= 0.15)
        no_tartaro = to_quar or (denom_mod >= MIN_AMOSTRA and taxa_mod < 50.0)
        item = {
            "model": modelo,
            "total": tot,
            "ok": ok,
            "falhas": falhas,
            "falhas_modelo": falhas_mod,
            "taxa_ok_pct": taxa_mod if falhas != falhas_mod else taxa,
            "duracao_media_s": dur_ok,
            "timeouts_24h": to24,
            "ok_24h": o24,
            "falhas_24h": f24,
            "score_16gb": score,
            "no_tartaro": no_tartaro,
            "em_quarentena": no_tartaro,
        }
        eh_remoto = modelo.startswith(("nvidia/", "claude/", "agy/", "api/"))
        ranking.append(item)
        por_modelo[modelo] = item
        if not eh_remoto and denom_mod >= MIN_AMOSTRA and taxa_mod < 50.0:
            fracos.append(item)
        if not eh_remoto and to_quar:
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
                "score_16gb": round(80.0 + bonus, 1), "no_tartaro": False, "em_quarentena": False,
            }
        melhores_ord.append(it)

    melhores_ord.sort(key=lambda x: (1 if x["em_quarentena"] else 0, -x["score_16gb"]))
    if melhores_ord:
        melhor_item = melhores_ord[0]

    visao_cands = [m for m in instalados if _eh_modelo_visao(m)]
    for m_vis, _ in CANDIDATOS_VISAO:
        if m_vis not in visao_cands and m_vis in por_modelo:
            visao_cands.append(m_vis)
    visao_ord: list[dict] = []
    for m in visao_cands:
        if m in por_modelo:
            it = dict(por_modelo[m])
        else:
            bonus = next((b for pref, b in _BONUS_VISAO if m.startswith(pref)), 0.0)
            it = {
                "model": m, "total": 0, "ok": 0, "falhas": 0, "taxa_ok_pct": 100.0,
                "duracao_media_s": 0.0, "timeouts_24h": 0, "ok_24h": 0, "falhas_24h": 0,
                "score_16gb": round(80.0 + bonus, 1), "no_tartaro": False, "em_quarentena": False,
            }
        visao_ord.append(it)
    visao_ord.sort(key=lambda x: (1 if x["em_quarentena"] else 0, -x["score_16gb"]))
    melhor_visao = visao_ord[0]["model"] if visao_ord else None

    escolha_atual = db.kv_get(KV_ESCOLHA) or {}
    return {
        "modelos_ativos_7d": len(ranking),
        "modelos_fracos": len(fracos),
        "modelos_tartaro": len(quarentena),
        "modelos_quarentena": len(quarentena),
        "fracos": fracos,
        "tartaro": quarentena,
        "quarentena": quarentena,
        "ranking": ranking[:12],
        "candidatos_guardiao": melhores_ord[:8],
        "recomendado_guardiao": melhor_item["model"] if melhor_item else escolha_atual.get("modelo_guardioes"),
        "candidatos_visao": visao_ord[:6],
        "recomendado_visao": melhor_visao or escolha_atual.get("modelo_visao"),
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


def _stats_por_agente_modelo(agora: float | None = None) -> dict[tuple[str, str], dict]:
    """Desempenho real (7d) de cada par (agente/categoria, modelo) em `ai_tasks`."""
    now = time.time() if agora is None else float(agora)
    rows = db.query(
        "SELECT category, model, count(*) total, "
        "sum(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) ok, "
        "sum(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) falhas, "
        "avg(CASE WHEN status = 'completed' THEN duration_s END) dur_s "
        "FROM ai_tasks WHERE created_at >= ? GROUP BY category, model",
        (now - 7 * 86400,),
    )
    out: dict[tuple[str, str], dict] = {}
    for r in rows:
        cat = str(r.get("category") or "").lower()
        mod = str(r.get("model") or "")
        ok = int(r.get("ok") or 0)
        fal = int(r.get("falhas") or 0)
        den = ok + fal
        out[(cat, mod)] = {
            "total": int(r.get("total") or 0),
            "ok": ok,
            "falhas": fal,
            "taxa_ok_pct": round(ok / den * 100, 1) if den else 100.0,
            "dur_s": round(float(r.get("dur_s") or 0), 1),
        }
    return out


def definir_arma_agente(agente: str, modelo: str | None) -> dict:
    """Fixa manualmente uma arma (modelo) para um agente ou limpa (`None`/`""`) para voltar ao modo automático."""
    ag = (agente or "").strip().lower()
    if ag not in PERFIS_ARMAS_AGENTE:
        raise ValueError(f"agente '{agente}' não existe na matriz do Prometeu")
    ov = db.kv_get(KV_ARMAS_OVERRIDES) or {}
    m = (modelo or "").strip()
    if not m:
        ov.pop(ag, None)
    else:
        ov[ag] = m
    db.kv_set(KV_ARMAS_OVERRIDES, ov)
    panteao.registrar_acao(
        agente=AGENTE, tipo="override_arma_agente", alvo=ag, severidade="baixa",
        detalhe=f"Arma de {ag} definida como {m or 'automático (Prometeu)'}",
        acao_tomada=f"Override salvo para {ag}: {m or 'automático'}",
        modelo=m or None, status="tratado",
    )
    return arma_para_agente(ag)


def arma_para_agente(
    agente: str,
    *,
    instalados: list[str] | None = None,
    saude: dict | None = None,
    stats_ag: dict | None = None,
) -> dict:
    """Prometeu escolhe a melhor Arma específica para o agente (respeitando perfil, RAM 16 GB, quarentena e override)."""
    ag = (agente or "").strip().lower()
    perfil = PERFIS_ARMAS_AGENTE.get(ag) or PERFIS_ARMAS_AGENTE["atlas"]
    s = saude or coletar_saude(instalados_override=instalados)
    cands = list(s.get("candidatos_guardiao") or [])
    por_m = {c["model"]: c for c in cands}
    nomes_inst = [c["model"] for c in cands]
    st_map = stats_ag if stats_ag is not None else _stats_por_agente_modelo()

    ov = (db.kv_get(KV_ARMAS_OVERRIDES) or {}).get(ag)
    escolhido = None
    motivo = ""
    override_manual = False

    if ov and (not nomes_inst or ov in nomes_inst):
        escolhido = ov
        override_manual = True
        motivo = "Override manual do operador"
    else:
        # 0. Prioridade científica: se a Arena já provou um campeão instalado (não quarentenado) para a função do agente!
        quarentenados = {c["model"] for c in cands if c.get("em_quarentena")}
        campeao_arena = None
        if nomes_inst:
            try:
                from . import arena_prometeu
                campeao_arena = arena_prometeu.melhor_modelo_para_funcao(
                    perfil.get("funcao", "triagem_json"), instalados=nomes_inst, excluir=quarentenados,
                )
            except Exception:
                campeao_arena = None
        if campeao_arena and campeao_arena.get("fonte") == "arena":
            escolhido = campeao_arena["model"]
            selo = "Campeão da Arena" if campeao_arena.get("qualidade") == "boa" else "Melhor disponível na Arena"
            motivo = f"{selo} em {perfil.get('funcao')} ({campeao_arena['nota_pct']}% · {campeao_arena['latencia_s']}s)"
        else:
            # 1. Tenta seguir a ordem de preferência do perfil pegando o primeiro instalado que NÃO esteja em quarentena
            saudaveis_pref = []
            for pref in perfil["preferencia"]:
                match = next((m for m in nomes_inst if m == pref or m.startswith(pref)), None)
                if not match:
                    continue
                info_m = por_m.get(match) or {}
                st_a = st_map.get((ag, match))
                ruim_no_agente = bool(st_a and (st_a["ok"] + st_a["falhas"]) >= 3 and st_a["taxa_ok_pct"] < 50.0)
                if not info_m.get("em_quarentena") and not ruim_no_agente:
                    saudaveis_pref.append((match, info_m, st_a))
            if saudaveis_pref:
                escolhido, info_m, _ = saudaveis_pref[0]
                motivo = f"Perfil {perfil['faixa_ideal']} saudável (score 16GB={info_m.get('score_16gb', '-')})"
            elif cands:
                nao_q = [c for c in cands if not c.get("em_quarentena")]
                top = nao_q[0] if nao_q else cands[0]
                escolhido = top["model"]
                motivo = (
                    f"Fallback global 16GB (score={top.get('score_16gb', '-')})"
                    if nao_q
                    else f"Todos no Tártaro — usando melhor disponível ({top.get('score_16gb', '-')})"
                )
            else:
                escolhido = modelo_recomendado() or atlas.modelo_preferido()
                motivo = "Fallback titular padrão"

    # A nota mostrada é a do modelo entregue, nunca a do campeão que não foi escolhido
    nota_esc = None
    if not override_manual:
        from . import arena_prometeu
        nota_esc = next((float(r["nota_pct"]) for r in arena_prometeu.provas_validas()
                         if r["model"] == escolhido and r["funcao"] == perfil.get("funcao")), None)
    info_esc = por_m.get(escolhido) or {}
    st_ag_esc = st_map.get((ag, escolhido)) or {"total": 0, "ok": 0, "falhas": 0, "taxa_ok_pct": None, "dur_s": 0.0}
    pb = playbooks.ler_playbook(ag) if (ag in playbooks.AGENTES_PLAYBOOK or (playbooks.PLAYBOOKS_DIR / f"{ag}.md").is_file()) else {"versao_hash": None, "licoes_count": 0, "tamanho_chars": 0}
    return {
        "agente": ag,
        "funcao": perfil.get("funcao", "triagem_json"),
        "missao": perfil["missao"],
        "faixa_ideal": perfil["faixa_ideal"],
        "por_que": perfil["por_que"],
        "modelo": escolhido,
        "arma": arsenal.descrever_arma(escolhido),
        "num_ctx": perfil["num_ctx"],
        "temperature": perfil["temperature"],
        "no_tartaro": bool(info_esc.get("em_quarentena")),
        "em_quarentena": bool(info_esc.get("em_quarentena")),
        "score_16gb": info_esc.get("score_16gb"),
        "ia_agente_7d": st_ag_esc,
        "override_manual": override_manual,
        "qualidade_arena": None if nota_esc is None else (
            "boa" if nota_esc >= arena_prometeu.NOTA_MINIMA_ARMA_BOA else "aceitavel" if nota_esc >= 60.0 else "fraca"),
        "nota_arena_pct": nota_esc,
        "motivo": motivo,
        "playbook_versao": pb.get("versao_hash"),
        "playbook_licoes": pb.get("licoes_count", 0),
        "playbook_chars": pb.get("tamanho_chars", 0),
    }


def escolher_arma_para_tarefa(
    funcao: str | None = None,
    *,
    categoria: str | None = None,
    instalados: list[str] | None = None,
    tem_imagens: bool = False,
    modelos_permitidos: list[str] | None = None,
) -> dict:
    """Roteador oficial do 🔥 Prometeu: entrega a melhor arma comprovada na Arena para qualquer tipo de tarefa."""
    from . import arena_prometeu

    mapa_cat = {
        "sdlc": "codigo_patch", "atlas": "codigo_patch", "codigo": "codigo_patch", "patch": "codigo_patch",
        "odisseu": "sdd_spec", "spec": "sdd_spec", "jira": "sdd_spec", "semideus": "sdd_spec",
        "dba": "sql_dados", "demeter": "sql_dados", "sql": "sql_dados", "arquimedes": "sql_dados",
        "egide": "devsecops", "seguranca": "devsecops", "security": "devsecops",
        "socrates": "juiz_kpi", "kpi": "juiz_kpi",
        "cerbero": "triagem_json", "hestia": "triagem_json", "hermes": "triagem_json", "argos": "triagem_json",
        "nemesis": "triagem_json", "olimpo": "triagem_json", "triagem": "triagem_json",
        "investigador": "analise", "analisar": "analise", "sintese": "analise", "analise": "analise", "conversar": "analise",
        "visao": "visao", "vision": "visao", "frames": "visao", "imagens": "visao",
    }
    mapa_cat["iris"] = "triagem_json"
    fn = (funcao or "").strip().lower()
    if tem_imagens or fn in ("visao", "vision", "frames", "imagens"):
        fn = "visao"
    elif fn not in arena_prometeu.FUNCOES and fn != "analise":
        cat_k = (categoria or "").strip().lower()
        fn = mapa_cat.get(fn) or mapa_cat.get(cat_k) or "codigo_patch"

    s = coletar_saude(instalados_override=instalados)
    ram_apertada = _ram_apertada()
    permitidos = [m.strip() for m in (modelos_permitidos or []) if str(m or "").strip()]
    ranking_map = {r["model"]: r for r in (s.get("ranking") or [])}

    if fn == "visao":
        vis_inst = [c["model"] for c in (s.get("candidatos_visao") or []) if _eh_modelo_visao(c["model"])]
        if instalados is not None:
            vis_inst = [m for m in instalados if _eh_modelo_visao(m)]
        universo_vis = [m for m in permitidos if _eh_modelo_visao(m)] if permitidos else []
        if not universo_vis:
            universo_vis = list(dict.fromkeys([*[m for m, _ in CANDIDATOS_VISAO], *vis_inst]))
        quarentena_vis = {
            c["model"] for c in (s.get("candidatos_visao") or []) if c.get("em_quarentena")
        } | {
            m for m, info in ranking_map.items() if _eh_modelo_visao(m) and info.get("em_quarentena")
        }
        # Se RAM apertada ou o 7B/maior está em quarentena, prioriza modelos de visão mais leves (ex.: 3b)
        ordenados_vis = sorted(
            universo_vis,
            key=lambda m: (
                0 if (m in vis_inst or not vis_inst) else 1,
                1 if m in quarentena_vis else 0,
                0 if (ram_apertada and any(tok in m.lower() for tok in (":3b", ":2b"))) else (
                    1 if ram_apertada else (0 if ":7b" in m.lower() else 1)
                ),
            ),
        )
        saudaveis_vis = [m for m in ordenados_vis if m not in quarentena_vis]
        mod = (saudaveis_vis[0] if saudaveis_vis else (ordenados_vis[0] if ordenados_vis else "qwen2.5vl:3b"))
        ctx = _ctx_seguro_modelo(mod, "visao", pressao_ram=ram_apertada)
        motivo = (
            f"Prometeu (visão): {mod} (num_ctx={ctx}"
            + (", RAM apertada" if ram_apertada else "")
            + (", alternativa ao Tártaro" if quarentena_vis else "")
            + ")"
        )
        return {
            "funcao": "visao",
            "model": mod,
            "arma": arsenal.descrever_arma(mod),
            "qualidade": "visao",
            "nota_arena_pct": None,
            "num_ctx": ctx,
            "temperature": 0.2,
            "motivo": motivo,
        }

    cands = list(s.get("candidatos_guardiao") or [])
    if permitidos:
        perm_txt = {m for m in permitidos if not _eh_modelo_visao(m) and "whisper" not in m.lower() and "embed" not in m.lower()}
        if perm_txt:
            cands = [c for c in cands if c["model"] in perm_txt]
            if not cands:
                for pm in perm_txt:
                    r_info = ranking_map.get(pm) or {}
                    cands.append({
                        "model": pm,
                        "score_16gb": r_info.get("score_16gb", 80.0),
                        "em_quarentena": bool(r_info.get("em_quarentena")),
                    })

    nomes_inst = [c["model"] for c in cands]
    quarentenados = {c["model"] for c in cands if c.get("em_quarentena")}

    if fn == "analise":
        pref_analise = ("phi4:14b", "gemma2:9b", "qwen2.5:7b", "qwen2.5-coder:7b", "llama3:8b", "qwen2.5:3b", "qwen2.5-coder:3b")
        nao_q = [c["model"] for c in cands if not c.get("em_quarentena")]
        mod = None
        if ram_apertada:
            leves = [m for m in ("qwen2.5:3b", "qwen2.5-coder:3b", "gemma2:9b", "qwen2.5:7b", "qwen2.5-coder:7b") if m in nao_q]
            if leves:
                mod = leves[0]
        if not mod:
            mod = next((m for m in pref_analise if m in nao_q), None)
        if not mod:
            mod = (nao_q[0] if nao_q else None)
        if not mod:
            # Todos em quarentena: prefere o menor permitido para evitar timeout/swap
            todos = [c["model"] for c in cands] or [m for m in permitidos if not _eh_modelo_visao(m) and "whisper" not in m.lower()]
            todos.sort(key=lambda m: (0 if ":3b" in m.lower() or ":1.5b" in m.lower() else (1 if ":7b" in m.lower() or ":9b" in m.lower() else 2)))
            mod = todos[0] if todos else (modelo_recomendado() or atlas.modelo_preferido())
        ctx = _ctx_seguro_modelo(mod, "analise", pressao_ram=ram_apertada)
        return {
            "funcao": "analise",
            "model": mod,
            "arma": arsenal.descrever_arma(mod),
            "qualidade": "analise",
            "nota_arena_pct": None,
            "num_ctx": ctx,
            "temperature": 0.25,
            "motivo": f"Prometeu (análise): {mod} (num_ctx={ctx}" + (", RAM apertada" if ram_apertada else "") + ")",
        }

    melhor = arena_prometeu.melhor_modelo_para_funcao(fn, instalados=nomes_inst, excluir=quarentenados) if nomes_inst else None
    if melhor:
        mod = melhor["model"]
        qual = melhor.get("qualidade", "boa")
        nota = melhor.get("nota_pct")
        motivo = f"Prometeu ({qual}): {mod} com {nota}% na Arena em {fn} ({melhor.get('latencia_s')}s)"
    else:
        # Fallback ordenado pelos especialistas da função que estejam instalados e fora da quarentena
        mod = None
        for cand_m, _ in CANDIDATOS_POR_FUNCAO.get(fn, ()):
            if cand_m in nomes_inst and cand_m not in quarentenados:
                mod = cand_m
                break
        if not mod:
            nao_q = [c["model"] for c in cands if not c.get("em_quarentena")]
            mod = (nao_q[0] if nao_q else (nomes_inst[0] if nomes_inst else (modelo_recomendado() or atlas.modelo_preferido())))
        qual = "sem_prova"
        nota = None
        motivo = f"Fallback especialista para {fn} (aguardando prova na Arena)"

    ctx = _ctx_seguro_modelo(mod, fn, pressao_ram=ram_apertada)
    temp = 0.05 if fn == "juiz_kpi" else (0.1 if fn in ("triagem_json", "devsecops", "sql_dados") else 0.15)
    return {
        "funcao": fn,
        "model": mod,
        "arma": arsenal.descrever_arma(mod),
        "qualidade": qual,
        "nota_arena_pct": nota,
        "num_ctx": ctx,
        "temperature": temp,
        "motivo": motivo,
    }


# Regra do Felipe (23/12/2026): todo agente que chega na Fila de IA pede a LLM ao Prometeu.
_FORA_DA_REGRA = frozenset({
    "prometeu_arena", "prova_codigo", "provas_codigo", "ficha_tecnica", "model_cards",   # prova: roda o modelo testado
    "sdlc", "zeus",                                                                      # já pedem ao Prometeu antes
})
_SO_DO_MODELO = ("tools", "template", "raw", "suffix")      # pedido amarrado a um modelo: trocar quebraria
_PEDIDOS: dict[tuple, tuple[float, str]] = {}


def local_primeiro() -> bool:
    """Felipe, 30/12/2026: a nuvem só entra depois que um modelo local testado tentar e falhar."""
    return os.environ.get("GATEWAY_LOCAL_PRIMEIRO", "1") != "0"


def arma_local(funcao: str) -> str:
    """O modelo local instalado, fora do Tártaro e com nota na função que mais acerta. Vazio = não há: quem pede espera."""
    from . import arena_prometeu, tartaro
    banidas = {m["model"] for m in tartaro.modelos_no_tartaro()}
    acerto = arena_prometeu.acerto_na_esteira() if funcao == "codigo_patch" else {}
    cands = []
    for p in arena_prometeu._placar_unificado():
        f = (p.get("funcoes") or {}).get(funcao)
        if f and p.get("instalado") and p["model"] not in banidas and p.get("aptidao") != "barrado":
            nota = float(f.get("nota_pct") or 0)
            cands.append((acerto.get(p["model"], nota / 100 * arena_prometeu.PESO_SEM_HISTORICO), nota, p["model"]))
    return max(cands)[2] if cands else ""


def melhor_no_geral(permitidos: tuple = ()) -> str:
    """Instalada com as 6 provas e maior média; a até 5 pontos da primeira, vale a menor. Vazio = nenhuma serve."""
    from . import arena_prometeu, tartaro
    banidas = {m["model"] for m in tartaro.modelos_no_tartaro()}
    cands = []
    for p in arena_prometeu._placar_unificado():
        notas = [float(f.get("nota_pct") or 0) for f in (p.get("funcoes") or {}).values()]
        if (p.get("instalado") and p["model"] not in banidas and p.get("aptidao") != "barrado"
                and len(notas) >= len(arena_prometeu.FUNCOES) and (not permitidos or p["model"] in permitidos)):
            cands.append((sum(notas) / len(notas), float(p.get("size_gb") or 99), p["model"]))
    if not cands:
        return ""
    topo = max(c[0] for c in cands)
    return min((c for c in cands if c[0] >= topo - 5), key=lambda c: (c[1], -c[0]))[2]


def llm_para_fila(app: dict, kind: str, modelo: str, payload: dict, category: str, caller: str | None) -> str:
    """Modelo que a fila deve rodar. Sem resposta do Prometeu vale o pedido: a fila nunca para."""
    if os.environ.get("PROMETEU_REGRA", "1") != "1" or kind not in ("generate", "chat"):
        return modelo
    quem = (caller or "").strip().lower()
    if not quem and category == app.get("name") == "admin":
        return modelo                               # pedido manual do operador, não é agente
    if {quem, category} & _FORA_DA_REGRA or any(payload.get(k) for k in _SO_DO_MODELO):
        return modelo
    imagens = bool(payload.get("images")) or any(m.get("images") for m in payload.get("messages") or [])
    permitidos = tuple(((app.get("manifest") or {}).get("ai") or {}).get("models") or ())
    if "*" in permitidos:
        permitidos = ()                             # "*" é "qualquer modelo", não o nome de um
    agente = quem or category
    chave = (agente, category, imagens, permitidos)
    try:
        ate, escolhido = _PEDIDOS.get(chave, (0.0, ""))
        if time.time() >= ate:
            if agente in PERFIS_ARMAS_AGENTE and not imagens and not permitidos:
                escolhido = preparar_combate(agente, "")[0]
            elif imagens or agente in PERFIS_ARMAS_AGENTE:
                escolhido = escolher_arma_para_tarefa(
                    PERFIS_ARMAS_AGENTE.get(agente, {}).get("funcao"), categoria=category, tem_imagens=imagens,
                    modelos_permitidos=list(permitidos) or None)["model"]
            else:       # agente de app, sem prova própria: a melhor LLM no conjunto das provas
                escolhido = melhor_no_geral(permitidos)
            _PEDIDOS[chave] = (time.time() + 120.0, escolhido)
        if not escolhido or (permitidos and escolhido not in permitidos):
            return modelo
        instalados = atlas._modelos_instalados_fila()
        if instalados and escolhido not in instalados:      # escolha guardada de um modelo que já saiu do SSD
            _PEDIDOS.pop(chave, None)
            escolhido = arma_para_agente(agente)["modelo"] if agente in PERFIS_ARMAS_AGENTE else ""
            if escolhido not in instalados:
                return modelo
        return escolhido
    except Exception:
        log.exception("Prometeu: não escolhi LLM para %s; segue %s", agente, modelo)
        return modelo


def preparar_combate(agente: str, prompt: str, *, modelo_override: str | None = None) -> tuple[str, str, dict, dict]:
    """Prepara uma chamada de IA de qualquer agente: escolhe sua Arma no Prometeu + injeta o Manual `.md` + options ideais."""
    ag = (agente or "").strip().lower()
    perfil = PERFIS_ARMAS_AGENTE.get(ag) or PERFIS_ARMAS_AGENTE["atlas"]
    if modelo_override:
        mod = modelo_override
        ficha = {"agente": ag, "modelo": mod, "num_ctx": perfil["num_ctx"], "temperature": perfil["temperature"]}
    else:
        # Usa mapa salvo pelo Prometeu se fresco (<30 min) para manter custo zero na chamada
        cache = db.kv_get(KV_ARMAS_AGENTES) or {}
        item_c = (cache.get("agentes") or {}).get(ag)
        ov = (db.kv_get(KV_ARMAS_OVERRIDES) or {}).get(ag)
        if ov:
            mod = ov
            ficha = {"agente": ag, "modelo": mod, "num_ctx": perfil["num_ctx"], "temperature": perfil["temperature"]}
        elif item_c and item_c.get("modelo") and (time.time() - float(cache.get("atualizado_em") or 0)) < 1800:
            mod = item_c["modelo"]
            ficha = item_c
        else:
            ficha = arma_para_agente(ag)
            mod = ficha["modelo"]
    prompt_final, pb_meta = playbooks.aplicar_playbook(ag, prompt)
    tartaro_inj = False
    try:
        from . import tartaro
        if "[DOSSIÊ DO 🌋 TÁRTARO" not in prompt_final:
            ctx_tar = tartaro.contexto_llms_para_agente(ag, modelo_atual=mod, max_chars=900)
            if ctx_tar:
                prompt_final = f"{ctx_tar}\n\n{prompt_final}"
                tartaro_inj = True
    except Exception:
        pass
    options = {
        "temperature": float(ficha.get("temperature", perfil["temperature"])),
        "num_ctx": int(ficha.get("num_ctx", perfil["num_ctx"])),
        "num_predict": 1200,
    }
    meta = {
        "agente": ag,
        "modelo": mod,
        "playbook_versao": pb_meta.get("versao_hash"),
        "playbook_injetado": bool(pb_meta.get("injetado")),
        "tartaro_injetado": tartaro_inj,
    }
    return mod, prompt_final, options, meta


def matriz_armas_agentes(*, instalados_override: list[str] | None = None, saude: dict | None = None) -> dict:
    """Visão completa Agente × Arma × Manual `.md` × Eficiência N1/N2 + diagnóstico ('ok' | 'melhorar_md' | 'trocar_arma')."""
    playbooks.garantir_playbooks()
    s = saude or coletar_saude(instalados_override=instalados_override)
    st_map = _stats_por_agente_modelo()
    linhas: list[dict] = []
    precisam_md = 0
    precisam_arma = 0

    for ag in playbooks.AGENTES_PLAYBOOK:
        ficha = arma_para_agente(ag, instalados=instalados_override, saude=s, stats_ag=st_map)
        if ag in panteao.PANTEAO:
            met = panteao.metricas_agente(ag)
            sol_n1 = met.get("solucao_pct")
            del_n2 = met.get("delegacao_n2_pct")
            n2_pend = met.get("n2_pendentes", 0)
        elif ag == "semideus":
            from . import semideuses
            ms = semideuses.metricas_controle()
            sol_n1 = ms.get("autocura_pct")
            del_n2 = ms.get("delegacao_n2_pct")
            n2_pend = ms.get("n2_pendentes", 0)
        else:
            sol_n1, del_n2, n2_pend = None, None, 0

        ia7 = ficha["ia_agente_7d"]
        ia_taxa = ia7.get("taxa_ok_pct")
        ia_tot = ia7.get("total", 0)

        # Diagnóstico inteligente do Prometeu:
        # - Se o modelo está em quarentena ou taxa IA do agente < 60% -> trocar_arma
        # - Se a arma está saudável, mas o agente delega >= 40% para N2 ou resolve < 50% em N1 -> melhorar_md!
        if ficha["em_quarentena"] or (ia_tot >= 3 and ia_taxa is not None and ia_taxa < 60.0):
            diag_tipo = "trocar_arma"
            diag_texto = f"Arma instável ({ficha['modelo']}): trocar/instalar arma {ficha['faixa_ideal']} mais leve"
            precisam_arma += 1
        elif (del_n2 is not None and del_n2 >= 40.0) or (sol_n1 is not None and sol_n1 < 50.0):
            diag_tipo = "melhorar_md"
            diag_texto = f"Arma ok, mas delegação N2 em {del_n2 or 0}% / N1 em {sol_n1 or 0}% → refinar {ag}.md!"
            precisam_md += 1
        else:
            diag_tipo = "ok"
            diag_texto = "Arma e Manual .md calibrados"

        linhas.append({
            **ficha,
            "solucao_n1_pct": sol_n1,
            "delegacao_n2_pct": del_n2,
            "n2_pendentes": n2_pend,
            "diagnostico_tipo": diag_tipo,
            "diagnostico_texto": diag_texto,
        })

    return {
        "timestamp": time.time(),
        "total_agentes": len(linhas),
        "precisam_melhorar_md": precisam_md,
        "precisam_trocar_arma": precisam_arma,
        "armas_disponiveis": [c["model"] for c in (s.get("candidatos_guardiao") or [])],
        "agentes": linhas,
    }


def refinar_playbook_com_ia(agente: str, *, pedir: Callable[..., dict] | None = None) -> dict:
    """Prometeu usa a fila de IA para melhorar o `.md` de um agente com base nas delegações N2 e falhas reais dele."""
    ag = (agente or "").strip().lower()
    if ag not in PERFIS_ARMAS_AGENTE:
        raise ValueError(f"agente '{agente}' desconhecido")
    pb_atual = playbooks.ler_playbook(ag)
    dels = atlas.listar_delegacoes(limit=10, origem=ag)
    resumo_dels = [{"titulo": d.get("titulo"), "acao": str(d.get("acao_pedida") or "")[:160]} for d in dels[:6]]
    prompt = (
        f"Você é 🔥 Prometeu, especialista em otimizar Manuais Operacionais (.md) para LLMs locais (7B–14B).\n"
        f"Analise o manual atual do agente `{ag}` e as delegações N2 recentes dele.\n"
        "Seu objetivo é MELHORAR o manual `.md` com regras mais claras e exemplos práticos para que o modelo local "
        "resolva mais casos sozinho em N1 (sem delegar cedo demais para N2 e sem errar JSON).\n"
        "Mantenha o manual ENXUTO (máximo 2200 caracteres) e em Português do Brasil.\n"
        'Responda SOMENTE JSON válido: {"resumo_melhoria": "...", "novo_markdown": "# ...\\n..."}\n\n'
        f"MANUAL ATUAL ({ag}.md):\n{pb_atual['conteudo']}\n\n"
        f"DELEGAÇÕES N2 RECENTES DO AGENTE:\n{json.dumps(resumo_dels, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, f"refinar playbook {ag}.md")
    if not resp.get("ok"):
        return {"ok": False, "error": resp.get("error") or "falha na fila de IA"}
    dados = atlas._extrair_json(str(resp.get("response") or ""))
    novo_md = str((dados or {}).get("novo_markdown") or "").strip() if isinstance(dados, dict) else ""
    resumo = str((dados or {}).get("resumo_melhoria") or "Manual refinado pelo Prometeu")[:240]
    if len(novo_md) < 80:
        return {"ok": False, "error": "LLM não retornou um Markdown válido suficientemente completo"}
    salvo = playbooks.salvar_playbook(ag, novo_md, autor="prometeu_ia")
    panteao.registrar_acao(
        agente=AGENTE, tipo="refinar_playbook_ia", alvo=f"{ag}.md", severidade="baixa",
        detalhe=resumo, acao_tomada=f"Manual {ag}.md atualizado para v{salvo['versao_hash']} ({salvo['tamanho_chars']} chars)",
        modelo=resp.get("model"), task_id=resp.get("task_id"), status="autocura",
    )
    return {"ok": True, "agente": ag, "resumo_melhoria": resumo, "playbook": salvo}


def calibrar_modelo_titular(saude: dict, now: float) -> dict | None:
    """Prometeu promove o melhor modelo estável para os 16 GB e bane modelos com timeout recorrente para o 🌋 Tártaro."""
    cands = list(saude.get("candidatos_guardiao") or [])
    if not cands:
        return None
    escolhido = cands[0]
    ant = db.kv_get(KV_ESCOLHA) or {}
    modelo_novo = escolhido["model"]
    quarentena_nomes = [x["model"] for x in cands if x.get("em_quarentena")]
    motivo = (
        f"Score 16GB={escolhido['score_16gb']} (ok={escolhido['taxa_ok_pct']}%, timeouts 24h={escolhido['timeouts_24h']}, lat={escolhido['duracao_media_s']}s)"
        + (f"; no Tártaro por timeout/falha: {', '.join(quarentena_nomes)}" if quarentena_nomes else "")
    )
    nova_esc = {
        "modelo_guardioes": modelo_novo,
        "modelo_visao": saude.get("recomendado_visao"),
        "score_16gb": escolhido["score_16gb"],
        "tartaro": quarentena_nomes,
        "quarentena": quarentena_nomes,
        "motivo": motivo,
        "todos_no_tartaro": bool(escolhido.get("em_quarentena")),
        "todos_em_quarentena": bool(escolhido.get("em_quarentena")),
        "atualizado_em": now,
    }
    db.kv_set(KV_ESCOLHA, nova_esc)
    return {
        "trocou": ant.get("modelo_guardioes") != modelo_novo,
        "anterior": ant.get("modelo_guardioes"),
        "novo": modelo_novo,
        "motivo": motivo,
        "todos_no_tartaro": bool(escolhido.get("em_quarentena")),
        "todos_em_quarentena": bool(escolhido.get("em_quarentena")),
    }


def requisitar_arma(agente: str, *, modelo: str | None = None, sincrono: bool = False) -> dict:
    """Orquestração completa: Agente → 🔥 Prometeu escolhe arma → 🐺 Cérbero aciona 🏺 Héstia (SSD) e instala na Fila de IA."""
    from . import cerbero
    ag = (agente or "").strip().lower()
    mod = (modelo or "").strip()
    if not mod:
        ficha = arma_para_agente(ag)
        mod = ficha["modelo"]
    return cerbero.preparar_e_instalar_arma(mod, solicitante=f"prometeu:{ag}", sincrono=sincrono)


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

        # 2. Tártaro (ex-quarentena) por timeouts recorrentes (swap/llama-server nos 16 GB)
        for qm in saude["quarentena"]:
            modelo = qm["model"]
            sdlc_perfil.avisar(
                modelo,
                f"Prometeu: {qm['timeouts_24h']} timeouts em 24h (pressão de RAM nos 16 GB); preferir modelo mais leve ou menor num_ctx",
                f"prometeu_timeout_24h_{qm['timeouts_24h']}",
            )
            try:
                from . import tartaro
                tartaro.banir_modelo(
                    modelo,
                    motivo=f"{qm['timeouts_24h']} timeouts em 24h (ok={qm['taxa_ok_pct']}%, lat={qm['duracao_media_s']}s)",
                    categoria_principal="timeout",
                    agente_afetado="prometeu",
                    falhas_24h=int(qm.get("falhas_24h") or 0),
                    timeouts_24h=int(qm.get("timeouts_24h") or 0),
                    taxa_ok_7d=float(qm.get("taxa_ok_pct") or 0.0),
                    erros_comuns=[f"timeout ({qm['timeouts_24h']}x em 24h)"],
                )
            except Exception:
                pass
            acoes.append(panteao.registrar_acao(
                agente=AGENTE,
                tipo="quarentena_timeout",
                alvo=modelo,
                severidade="alta",
                detalhe=f"{modelo} teve {qm['timeouts_24h']} timeouts em 24h (lat ok={qm['duracao_media_s']}s)",
                acao_tomada=f"Banido para o 🌋 Tártaro; titular ativo agora é {(cal or {}).get('novo') or 'alternativo'}",
                modelo=modelo,
                status="autocura",
            ))

        # 3. Modelos abaixo de 50% de acerto -> reforça perfil, registra no Tártaro e delega revisão para 🧠 Métis (N2)
        for m in saude["fracos"]:
            modelo = m["model"]
            taxa = m["taxa_ok_pct"]
            sdlc_perfil.avisar(
                modelo,
                f"Prometeu: taxa de acerto em {taxa}% nos últimos 7d ({m['ok']}/{m['ok'] + m['falhas']}); seguir formato estrito",
                f"prometeu_7d_{taxa}pct",
            )
            try:
                from . import tartaro
                errs_m = db.query(
                    "SELECT error FROM ai_tasks WHERE model = ? AND status = 'failed' AND created_at >= ? "
                    "AND COALESCE(error, '') <> '' ORDER BY created_at DESC LIMIT 5",
                    (modelo, now - 7 * 86400),
                )
                cat_real = (
                    tartaro.classificar_erro(str(errs_m[0]["error"]), origem="ai_queue")[0]
                    if errs_m else "json_invalido"
                )
                erros_comuns = [f"taxa_ok_7d={taxa}%"] + [str(r["error"])[:120] for r in errs_m[:2]]
                tartaro.banir_modelo(
                    modelo,
                    motivo=f"Taxa 7d em {taxa}% ({m['ok']} ok / {m['falhas']} falhas)",
                    categoria_principal=cat_real,
                    agente_afetado="prometeu",
                    falhas_24h=int(m.get("falhas_24h") or 0),
                    timeouts_24h=int(m.get("timeouts_24h") or 0),
                    taxa_ok_7d=float(taxa),
                    erros_comuns=erros_comuns,
                )
            except Exception:
                pass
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
                arquivos_sugeridos="gateway/ai_queue.py",   # sdlc_laco mora no repo sdlc
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="modelo_fraco", alvo=modelo, severidade="alta",
                    detalhe=f"{modelo} com {taxa}% de sucesso em 7d",
                    acao_tomada=f"Delegado para 🧠 Métis ({d['delegacao_id']})",
                    modelo=modelo, delegacao_id=d["delegacao_id"], status="delegado",
                ))

        # 3B. Reabilita modelos no Tártaro que voltaram a ficar saudáveis nos 16 GB
        try:
            from . import tartaro
            em_q_nomes = {x["model"] for x in saude["quarentena"]}
            fracos_nomes = {x["model"] for x in saude["fracos"]}
            ranking_por_mod = {x["model"]: x for x in (saude.get("ranking") or [])}
            cands_inst = {c["model"] for c in (saude.get("candidatos_guardiao") or [])}
            for b in tartaro.modelos_no_tartaro(apenas_banidos=True):
                mod_b = b["model"]
                if mod_b in em_q_nomes or mod_b in fracos_nomes:
                    continue
                if mod_b not in cands_inst and mod_b not in ranking_por_mod:
                    continue
                info_b = ranking_por_mod.get(mod_b) or {}
                taxa_b = float(info_b.get("taxa_ok_pct") if info_b.get("taxa_ok_pct") is not None else 100.0)
                to24_b = int(info_b.get("timeouts_24h") or 0)
                if taxa_b >= 50.0:
                    tartaro.reabilitar_modelo(
                        mod_b,
                        motivo=f"Recuperado nos 16 GB (ok={taxa_b}%, timeouts 24h={to24_b})",
                    )
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE,
                        tipo="reabilitar_modelo",
                        alvo=mod_b,
                        severidade="baixa",
                        detalhe=f"{mod_b} voltou ao verde (ok={taxa_b}%, timeouts 24h={to24_b})",
                        acao_tomada="Reabilitado automaticamente do Tártaro",
                        modelo=mod_b,
                        status="autocura",
                    ))
        except Exception:
            pass

        # 4. Se TODOS os modelos candidatos estiverem no Tártaro -> delega para 🧠 Métis
        if cal and cal.get("todos_em_quarentena"):
            d = atlas.criar_delegacao(
                alvo="prometeu:todos_modelos_instaveis",
                titulo="Todos os modelos locais instalados estão no 🌋 Tártaro por timeout/falha",
                acao_pedida=f"Nenhum modelo de código estável disponível nos 16 GB ({cal['motivo']}). Avaliar troca/instalação de modelo leve.",
                contexto=json.dumps(saude.get("candidatos_guardiao") or [], ensure_ascii=False)[:1400],
                prioridade="critica",
                arquivos_sugeridos="gateway/prometeu.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="sem_modelo_estavel", alvo="modelos", severidade="critica",
                    detalhe=cal["motivo"], acao_tomada=f"Delegado para 🧠 Métis ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))
        elif cal:
            del_inst = db.one(
                "SELECT delegacao_id FROM atlas_delegacoes WHERE alvo='prometeu:todos_modelos_instaveis' AND status IN ('pendente','em_andamento')",
            )
            if del_inst:
                atlas.atualizar_delegacao(
                    del_inst["delegacao_id"],
                    status="concluida",
                    resolucao=f"Autocura Prometeu: titular estável ativo ({cal['novo']})",
                )

        # 4B. Cobrança que já não é verdade sai da mesa da Métis
        fechadas = fechar_delegacoes_resolvidas(saude)
        if fechadas:
            acoes.append(panteao.registrar_acao(
                agente=AGENTE, tipo="delegacao_resolvida", alvo="metis", severidade="baixa",
                detalhe=", ".join(fechadas)[:450], acao_tomada=f"{len(fechadas)} delegação(ões) fechada(s): o problema passou",
                status="autocura",
            ))

        # 5. Calibração por agente: atribui Arma específica a cada um dos 14 agentes e reforça `.md` se delegar demais!
        mat = matriz_armas_agentes(instalados_override=instalados_override, saude=saude)
        db.kv_set(KV_ARMAS_AGENTES, {
            "atualizado_em": now,
            "agentes": {a["agente"]: {"modelo": a["modelo"], "num_ctx": a["num_ctx"], "temperature": a["temperature"], "faixa_ideal": a["faixa_ideal"], "playbook_versao": a["playbook_versao"]} for a in mat["agentes"]},
        })
        for ag_item in mat["agentes"]:
            if ag_item["diagnostico_tipo"] == "melhorar_md":
                lic = (
                    f"Delegação N2 atingiu {ag_item.get('delegacao_n2_pct') or 0}% com arma estável ({ag_item['modelo']}): "
                    f"esgote TODAS as ações de autocura N1 antes de abrir delegação e retorne JSON estrito."
                )
                r_lic = playbooks.anexar_licao(ag_item["agente"], lic, chave=f"anti_n2_{int(now // 86400)}")
                if r_lic.get("adicionada"):
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="calibrar_playbook_md", alvo=f"{ag_item['agente']}.md", severidade="media",
                        detalhe=ag_item["diagnostico_texto"],
                        acao_tomada=f"Prometeu reforçou docs/playbooks/{ag_item['agente']}.md (v{r_lic['playbook']['versao_hash']}) para reduzir delegação N2",
                        modelo=ag_item["modelo"], status="autocura",
                    ))

        # 6. Autonomia completa de Arsenal: Prometeu instala sozinho armas essenciais/campeãs faltantes
        #    (via 🐺 Cérbero → 🏺 Héstia → Fila de IA, 1 por vez) e avalia armas novas na Arena!
        if instalados_override is None:
            try:
                r_auto = garantir_arsenal_autonomo()
                if r_auto.get("acao"):
                    acoes.append(r_auto["acao"])
            except Exception as e:
                log.debug("Prometeu auto-equipamento ignorado: %s", e)

        try:
            from . import tartaro
            tartaro.gerar_documento_tartaro_llms()
        except Exception:
            pass

        fim = time.time()
        titular = (cal or {}).get("novo") or saude.get("recomendado_guardiao") or "-"
        resumo = f"Titular: {titular} · {saude['modelos_ativos_7d']} modelos · {mat['precisam_melhorar_md']} .md a melhorar · {saude['modelos_quarentena']} no Tártaro"
        panteao.marcar_passo(AGENTE, "vigiando", titular, resumo)
        return {"ok": True, "saude": saude, "calibracao": cal, "matriz_agentes": mat, "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def fechar_delegacoes_resolvidas(saude: dict) -> list[str]:
    """Fecha as delegações do Prometeu cujo motivo passou: modelo local que saiu dos fracos ou SLO de volta à meta.
    Modelo da NVIDIA fica de fora: quem mede é a Forja, e ele não entra na lista de fracos."""
    fracos = {m["model"] for m in (saude.get("fracos") or [])}
    slos_ok = {s["id"] for s in slos_agente(saude)["slos"] if s.get("ok")}
    fechadas = []
    for d in db.query("SELECT delegacao_id, alvo, titulo FROM atlas_delegacoes WHERE origem=? "
                      "AND status IN ('pendente','em_andamento')", (AGENTE,)):
        alvo = str(d["alvo"] or "").removeprefix("prometeu:")
        if alvo.startswith("socrates:prometeu:"):
            passou, motivo = alvo.split(":", 2)[2] in slos_ok, "a meta voltou ao verde"
        elif "abaixo de 50%" in str(d["titulo"] or "") and not alvo.startswith("nvidia/"):
            passou, motivo = alvo not in fracos, "o modelo não está mais abaixo de 50% nos últimos 7 dias"
        else:
            continue
        if passou:
            atlas.atualizar_delegacao(d["delegacao_id"], status="concluida", resolucao=f"Prometeu conferiu: {motivo}.")
            fechadas.append(alvo)
    return fechadas


def nao_baixar(modelo: str, instalados: list[str]) -> str | None:
    """Motivo para o Prometeu não baixar este modelo agora, ou None. Já provado: só se a Héstia for deixar ficar (senão
    ela apaga e ele baixa de novo); quem precisar usar, a fila baixa na hora. Sem as 6 provas: só quando dá para testar já (com a Arena ocupada a Héstia o apagava e ele era baixado de novo)."""
    from . import arena_prometeu, disco
    if arena_prometeu.tem_todas_as_provas(modelo):
        return None if disco.motivo_para_ficar(modelo) else "já fez as 6 provas e não tem 100% em tudo"
    if arena_prometeu.provando_agora() or any(
            "embed" not in m.lower() and not arena_prometeu.tem_todas_as_provas(m) for m in instalados):
        return "há modelo no SSD para testar antes"
    return None


def garantir_arsenal_autonomo(
    *,
    instalados_override: list[str] | None = None,
    baixando_override: list[str] | None = None,
    instalar_fn: Callable[..., dict] | None = None,
    avaliar_fn: Callable[[str], Any] | None = None,
    fila_livre_override: bool | None = None,
) -> dict:
    """Autonomia do 🔥 Prometeu: equipa sozinho o arsenal essencial + campeões da Arena (1 pull por vez) e prova armas novas."""
    from . import ai_queue, arena_prometeu, cerbero

    instalados = list(instalados_override) if instalados_override is not None else atlas._modelos_instalados_fila()
    if baixando_override is not None:
        em_download = list(baixando_override)
    else:
        try:
            q = ai_queue.get_queue()
            em_download = list((getattr(q, "_baixando_todos", None) or {}).keys())
            if instalar_fn is None:
                em_download.extend(m for m in cerbero.armas_em_instalacao() if m not in em_download)
        except Exception:
            em_download = []

    if em_download:
        return {"ok": True, "status": "download_em_andamento", "baixando": em_download, "acao": None}

    # 1. Monta lista de armas prioritárias: (a) Arsenal Essencial + (b) Campeões Gerais já comprovados (>= 75%)
    try:
        from . import tartaro
        nao_rodam = set((ai_queue.nao_rodam() or {}).keys())
        banidos = {str(b.get("model")) for b in tartaro.modelos_no_tartaro(apenas_banidos=True) if b.get("model")}
    except Exception:
        nao_rodam, banidos = set(), set()

    desejadas: list[tuple[str, str, float]] = [
        (m, fid, sz) for m, fid, sz in ARSENAL_ESSENCIAL if m not in nao_rodam
    ]
    from . import prometeu_leve
    leve = prometeu_leve.atual()
    if leve and leve not in nao_rodam:
        desejadas.insert(0, (leve, "triagem_json", prometeu_leve.TETO_GB))
    vistos = {m for m, _, _ in desejadas} | nao_rodam
    substitutas: list[tuple[str, str, float]] = []
    try:
        camps = arena_prometeu.campeoes_por_funcao(instalados=instalados)
        for fid in ("juiz_kpi", "triagem_json", "codigo_patch", "sdd_spec", "sql_dados", "devsecops"):
            cg = (camps.get(fid) or {}).get("campeao_geral")
            if cg and cg.get("model") and cg["model"] not in vistos and cg["model"] not in banidos:
                sz = float(cg.get("size_gb") or 99.0)
                if sz <= MAX_TAMANHO_AUTO_INSTALAR_GB and float(cg.get("nota_pct") or 0) >= arena_prometeu.NOTA_MINIMA_ARMA_BOA:
                    desejadas.append((cg["model"], fid, sz))
                    vistos.add(cg["model"])
            # Candidata substituta caso, após medir todas as instaladas, esta função continue sem arma boa (>= 75%)
            ci = (camps.get(fid) or {}).get("campeao_instalado")
            tem_boa = bool(ci and float(ci.get("nota_pct") or 0) >= arena_prometeu.NOTA_MINIMA_ARMA_BOA)
            if not tem_boa:
                for cand_m, cand_gb in CANDIDATOS_POR_FUNCAO.get(fid, ()):
                    if cand_m not in instalados and cand_m not in vistos and cand_m not in banidos and cand_gb <= MAX_TAMANHO_AUTO_INSTALAR_GB:
                        substitutas.append((cand_m, fid, cand_gb))
                        vistos.add(cand_m)
                        break
    except Exception:
        pass

    # 2. Se falta alguma arma essencial ou campeã comprovada, aciona 🐺 Cérbero → 🏺 Héstia → Fila de IA (1 por vez)
    #    Sem as 6 provas, só baixa quando dá para testar já (22/12/2026: com a Arena ocupada, a Héstia apagava a arma
    #    nova e o Prometeu a baixava de novo a cada ronda).
    fn_inst = instalar_fn or cerbero.preparar_e_instalar_arma
    for mod, fid, tam_gb in desejadas:
        if mod in instalados:
            continue
        if nao_baixar(mod, instalados):
            continue
        r_inst = fn_inst(mod, solicitante=f"prometeu:autonomo:{fid}", tamanho_gb=tam_gb, sincrono=False)
        st = str(r_inst.get("status") or "")
        if st == "cooldown_ssd":
            continue
        if st == "bloqueado_resultado":
            break       # o Talos segurou todo download: segue para a Arena, que só usa o que já está instalado
        if r_inst.get("ok") and not arena_prometeu.tem_todas_as_provas(mod):
            arena_prometeu._marcar_em_prova(mod, True)      # é a próxima a ser testada: a Héstia não apaga
        ac = panteao.registrar_acao(
            agente=AGENTE,
            tipo="auto_equipar_arma",
            alvo=mod,
            severidade="baixa",
            detalhe=" → ".join(r_inst.get("cadeia") or [])[:450],
            acao_tomada=f"🔥 Prometeu requisitou sozinho `{mod}` ({fid}) via Cérbero→Héstia→Fila ({st})",
            status="autocura" if r_inst.get("ok") else ("tratado" if st in ("sem_espaco_ssd", "bloqueado_resultado") else "erro"),
        )
        return {"ok": bool(r_inst.get("ok")), "status": st or "requisitada", "model": mod, "funcao": fid, "resultado": r_inst, "acao": ac}

    # 3. Antes de baixar extras: mede na Arena (P5) qualquer arma JÁ instalada que ainda não tem todas as 6 provas!
    #    A prova é P5 e espera a vez na fila (fundo roda nas brechas), então não precisa de fila vazia para começar.
    if arena_prometeu.provando_agora():
        return {"ok": True, "status": "arena_em_andamento", "acao": None}
    from . import horai
    if fila_livre_override is not False and instalados and not horai.poupar(time.time()):
        try:
            provas_cnt: dict[str, int] = {}
            for r in arena_prometeu.provas_validas():
                provas_cnt[r["model"]] = provas_cnt.get(r["model"], 0) + 1
            cortadas = arena_prometeu.em_prova()      # quem parou no meio continua antes de começar outra
            for mod in sorted(instalados, key=lambda m: m not in cortadas):
                if "embed" in mod.lower():
                    continue
                if provas_cnt.get(mod, 0) < len(arena_prometeu.FUNCOES):
                    if avaliar_fn is not None:
                        avaliar_fn(mod)
                    else:
                        threading.Thread(
                            target=arena_prometeu.avaliar_modelo,
                            args=(mod,),
                            kwargs={"so_faltam": True},
                            name=f"arena-auto-{mod[:20]}",
                            daemon=True,
                        ).start()
                    ac = panteao.registrar_acao(
                        agente=AGENTE,
                        tipo="auto_arena_arma",
                        alvo=mod,
                        severidade="baixa",
                        detalhe=f"Arma `{mod}` com {provas_cnt.get(mod, 0)}/{len(arena_prometeu.FUNCOES)} funções medidas",
                        acao_tomada=f"🔥 Prometeu iniciou Arena automática (P5) em `{mod}` para mapear suas forças",
                        modelo=mod,
                        status="autocura",
                    )
                    return {"ok": True, "status": "avaliando_arena", "model": mod, "acao": ac}
        except Exception:
            pass

    # 4. Todas as instaladas já foram medidas e ainda há função sem arma >= 75%? Puxa a próxima candidata especialista!
    for mod, fid, tam_gb in substitutas:
        if nao_baixar(mod, instalados):
            continue
        r_inst = fn_inst(mod, solicitante=f"prometeu:substituta:{fid}", tamanho_gb=tam_gb, sincrono=False)
        if r_inst.get("ok"):
            arena_prometeu._marcar_em_prova(mod, True)
        st = str(r_inst.get("status") or "")
        if st == "cooldown_ssd":
            continue
        ac = panteao.registrar_acao(
            agente=AGENTE,
            tipo="auto_equipar_substituta",
            alvo=mod,
            severidade="baixa",
            detalhe=" → ".join(r_inst.get("cadeia") or [])[:450],
            acao_tomada=f"🔥 Prometeu buscou substituta `{mod}` para `{fid}` (ainda sem arma >= 75%) via Cérbero→Héstia→Fila ({st})",
            status="autocura" if r_inst.get("ok") else ("tratado" if st in ("sem_espaco_ssd", "bloqueado_resultado") else "erro"),
        )
        return {"ok": bool(r_inst.get("ok")), "status": st or "requisitada", "model": mod, "funcao": fid, "resultado": r_inst, "acao": ac}

    return {"ok": True, "status": "arsenal_completo", "acao": None}


_COOLDOWN_PROVOCACAO: dict[str, float] = {}
_COOLDOWN_PROVOCACAO_S = 900.0  # 15 min por agente para evitar tempestade


def provocar_arma(
    agente: str,
    motivo: str,
    *,
    modelo_atual: str | None = None,
    forcar: bool = False,
    instalar_fn: Callable[..., dict] | None = None,
    avaliar_fn: Callable[[str], Any] | None = None,
) -> dict:
    """Qualquer agente (Odisseu, Sócrates, Atlas, Semideus...) provoca o 🔥 Prometeu quando sua arma falhou ou está fraca.

    Cadeia disparada: Agente → 🔥 Prometeu → 🐺 Cérbero → 🏺 Héstia (SSD / /Volumes/Opa) → Fila de IA / Arena P5.
    """
    ag = (agente or "").strip().lower()
    if ag not in PERFIS_ARMAS_AGENTE:
        ag = "atlas"
    now = time.time()
    if not forcar and instalar_fn is None and avaliar_fn is None:
        ult = _COOLDOWN_PROVOCACAO.get(ag, 0.0)
        if ult and (now - ult) < _COOLDOWN_PROVOCACAO_S:
            return {"ok": True, "status": "cooldown", "agente": ag}
        _COOLDOWN_PROVOCACAO[ag] = now

    perfil = PERFIS_ARMAS_AGENTE[ag]
    funcao = perfil.get("funcao", "triagem_json")
    ficha = arma_para_agente(ag)
    panteao.marcar_passo(AGENTE, "provocado", ag, f"{ag} provocou Prometeu ({funcao}): {motivo[:120]}")
    auto = garantir_arsenal_autonomo(instalar_fn=instalar_fn, avaliar_fn=avaliar_fn)
    panteao.registrar_acao(
        agente=AGENTE,
        tipo="provocacao_arma",
        alvo=ag,
        severidade="media",
        detalhe=f"Motivo ({funcao}): {motivo[:220]} | arma atual={modelo_atual or ficha.get('modelo')}",
        acao_tomada=f"🔥 Prometeu respondeu a {ag}: arma={ficha.get('modelo')} · arsenal={auto.get('status')}",
        modelo=ficha.get("modelo"),
        status="autocura",
    )
    from . import audit
    audit.record("prometeu", "provocacao_arma", target=ag, kind=funcao, status="ok")
    return {
        "ok": True,
        "status": auto.get("status") or "atendida",
        "agente": ag,
        "funcao": funcao,
        "arma_recomendada": ficha.get("modelo"),
        "arsenal": auto,
    }


def responder_socrates_modelo(
    kpi: dict[str, Any],
    pergunta: str,
    *,
    instalar_fn: Callable[..., dict] | None = None,
    avaliar_fn: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """🔥 Prometeu responde aos questionamentos de 🗣️ Sócrates sobre modelos disponíveis, notas baixas e histórico antigo."""
    from . import arena_prometeu, cerbero

    tipo = str(kpi.get("tipo_modelo_kpi") or "")
    mod = str(kpi.get("modelo_alvo") or "")
    fn = str(kpi.get("funcao_alvo") or "")
    if not mod:
        partes = str(kpi.get("kpi_id") or "").split(":")
        mod = ":".join(partes[2:4]) if len(partes) >= 4 else (partes[-1] if partes else "modelo")

    resp_ol = f"👑 Olimpo repassou a cobrança de 🗣️ Sócrates sobre o modelo `{mod}` ao 🔥 Prometeu."
    acao = ""
    st = "resolvido_n1"

    if tipo == "modelo_sem_prova":
        if avaliar_fn is not None:
            avaliar_fn(mod)
            acao = f"🔥 Prometeu iniciou Arena (P5) em `{mod}` para completar todas as 6 funções."
        else:
            auto = garantir_arsenal_autonomo()
            acao = f"🔥 Prometeu enfileirou avaliação na Arena para `{mod}` (arsenal={auto.get('status')})."
    elif tipo == "arma_nota_baixa":
        auto = garantir_arsenal_autonomo(instalar_fn=instalar_fn, avaliar_fn=avaliar_fn)
        acao = (
            f"🔥 Prometeu diagnosticou nota baixa de `{mod}` em `{fn}` ({kpi.get('valor')}): "
            f"não promove arma < 75% e acionou busca/calibração de substituta ({auto.get('status')})."
        )
        st = "em_ajuste"
    elif tipo == "modelo_historico":
        auto = garantir_arsenal_autonomo(instalar_fn=instalar_fn, avaliar_fn=avaliar_fn)
        acao = (
            f"🔥 Prometeu auditou histórico 7d vs 30d de `{mod}` ({kpi.get('valor')}): "
            f"modelos < 50% entram em quarentena e arsenal busca substituta ({auto.get('status')})."
        )
        st = "em_ajuste"
    else:  # modelo_nao_arma
        fn_inst = instalar_fn or cerbero.preparar_e_instalar_arma
        motivo = nao_baixar(mod, atlas._modelos_instalados_fila())
        r_inst = ({"ok": False, "status": f"não baixou: {motivo}"} if motivo else
                  fn_inst(mod, solicitante=f"prometeu:socrates:{fn or 'catalogo'}", sincrono=False))
        acao = f"🔥 Prometeu acionou 🐺 Cérbero → 🏺 Héstia para equipar `{mod}` ({r_inst.get('status')})."
        st = "resolvido_n1" if r_inst.get("ok") else "em_ajuste"

    panteao.registrar_acao(
        agente=AGENTE,
        tipo=f"socrates_{tipo or 'modelo'}",
        alvo=mod[:100],
        severidade="baixa",
        detalhe=pergunta[:260],
        acao_tomada=acao[:360],
        modelo=mod if mod else None,
        status="autocura",
        bucket_min=15,
    )
    return {
        "resposta_olimpo": resp_ol,
        "acao_n1": acao,
        "cobranca_n2": "",
        "delegacao_id": None,
        "status": st,
    }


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
        panteao.slo("modelos_quarentena", "Modelos no Tártaro", quar, "", "<= 1",
                    quar <= 1, critica=(quar >= 3), detalhe="banidos no Tártaro por timeout/falha"),
        panteao.slo("modelos_fracos", "Modelos < 50%", fracos, "", "= 0",
                    fracos == 0, critica=(fracos >= 2), detalhe="abaixo do mínimo SDLC"),
    ]
    return panteao.avaliar_slos(slos)


def estado_completo() -> dict:
    s = coletar_saude()
    av = slos_agente(s)
    mat = matriz_armas_agentes(saude=s)
    from . import arena_prometeu
    return panteao.estado_agente_generico(
        AGENTE, _worker,
        extra={"saude": s, "matriz_agentes": mat, "arena": arena_prometeu.resumo_arena(), "forja_nvidia": _forja_painel(), "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"]},
    )


def _forja_painel() -> dict | None:
    try:
        from . import forja_nvidia
        return forja_nvidia.painel()
    except Exception as e:
        log.warning("Prometeu: forja da NVIDIA sem painel: %s", e)
        return None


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
    # 🔥 Forja da NVIDIA (19/12/2026): o Prometeu prova os modelos da nuvem a cada 30 min. Só o Hércules e o
    # Asclépio os recebem (gateway/forja_nvidia.py); os agentes da fila continuam com as armas locais.
    from . import forja_nvidia
    forja_nvidia.start()
    return _worker
