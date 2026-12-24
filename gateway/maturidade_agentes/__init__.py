"""Motor de Maturidade 0–5 dos 14 Agentes do Gateway: 1.400 métricas 100% exclusivas (100 por agente).

Cobertura completa (14 agentes × 100 métricas = 1.400 únicas · 140 dimensões):
  Núcleo:        👑 olimpo (OLI), 🐺 cerbero (CER), 🧭 odisseu (ODI), 🏛️ atlas (ATL)
  Infra/Dados:   🏺 hestia (HES), 🛡️ egide (EGI), ⚡ hermes (HER), 🌾 demeter (DEM), 🧠 mnemosine (MNE)
  Inteligência:  🔥 prometeu (PRO), 👁️ argos (ARG), ⚖️ nemesis (NEM), 📐 arquimedes (ARQ), 🏛️ socrates (SOC)
"""
from __future__ import annotations

import json
import time
from typing import Any, Callable

from .. import db
from ..maturidade.base import NIVEIS_MATURIDADE, classificar_nivel
from .base import (
    META_AGENTES,
    ORDEM_AGENTES_GW,
    PREFIXOS_AGENTES,
    coletar_contexto_global,
)
from .infra import (
    DIMS_DEMETER,
    DIMS_EGIDE,
    DIMS_HERMES,
    DIMS_HESTIA,
    DIMS_MNEMOSINE,
    avaliar_demeter,
    avaliar_egide,
    avaliar_hermes,
    avaliar_hestia,
    avaliar_mnemosine,
)
from .inteligencia import (
    DIMS_ARGOS,
    DIMS_ARQUIMEDES,
    DIMS_NEMESIS,
    DIMS_PROMETEU,
    DIMS_SOCRATES,
    avaliar_argos,
    avaliar_arquimedes,
    avaliar_nemesis,
    avaliar_prometeu,
    avaliar_socrates,
)
from .jano import DIMS_JANO, avaliar_jano
from .caronte import DIMS_CARONTE, avaliar_caronte
from .nucleo import (
    DIMS_ATLAS,
    DIMS_CERBERO,
    DIMS_ODISSEU,
    DIMS_OLIMPO,
    avaliar_atlas,
    avaliar_cerbero,
    avaliar_odisseu,
    avaliar_olimpo,
)

CACHE_TTL_S = 60.0
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

AVALIADORES_AGENTES: dict[str, Callable[..., dict[str, Any]]] = {
    "olimpo": avaliar_olimpo,
    "cerbero": avaliar_cerbero,
    "odisseu": avaliar_odisseu,
    "atlas": avaliar_atlas,
    "hestia": avaliar_hestia,
    "egide": avaliar_egide,
    "hermes": avaliar_hermes,
    "prometeu": avaliar_prometeu,
    "argos": avaliar_argos,
    "mnemosine": avaliar_mnemosine,
    "nemesis": avaliar_nemesis,
    "arquimedes": avaliar_arquimedes,
    "demeter": avaliar_demeter,
    "socrates": avaliar_socrates,
    "jano": avaliar_jano,
    "caronte": avaliar_caronte,
}

DIMENSOES_POR_AGENTE: dict[str, tuple[dict[str, str], ...]] = {
    "olimpo": DIMS_OLIMPO,
    "cerbero": DIMS_CERBERO,
    "odisseu": DIMS_ODISSEU,
    "atlas": DIMS_ATLAS,
    "hestia": DIMS_HESTIA,
    "egide": DIMS_EGIDE,
    "hermes": DIMS_HERMES,
    "prometeu": DIMS_PROMETEU,
    "argos": DIMS_ARGOS,
    "mnemosine": DIMS_MNEMOSINE,
    "nemesis": DIMS_NEMESIS,
    "arquimedes": DIMS_ARQUIMEDES,
    "demeter": DIMS_DEMETER,
    "socrates": DIMS_SOCRATES,
    "jano": DIMS_JANO,
    "caronte": DIMS_CARONTE,
}


def limpar_cache(agente: str | None = None) -> None:
    if agente is None:
        _CACHE.clear()
    else:
        _CACHE.pop(str(agente), None)


def _meta_para(agente: str) -> dict[str, Any]:
    m = META_AGENTES.get(agente) or {}
    return {
        "id": agente,
        "nome": m.get("nome", agente),
        "icone": m.get("icone", "🤖"),
        "epiteto": m.get("epiteto", ""),
        "dominio": m.get("dominio", ""),
        "prioridade": m.get("prioridade", 3),
        "cor": m.get("cor", "#64748b"),
        "n2_nome": m.get("n2_nome", ""),
        "n2_icone": m.get("n2_icone", ""),
        "prefixo": m.get("prefixo", agente[:3].upper()),
    }


def calcular_maturidade_agente(
    agente: str,
    *,
    forcar: bool = False,
    persistir: bool = True,
    ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Executa avaliação completa das 100 métricas exclusivas de um agente do Gateway."""
    ag = str(agente or "").strip().lower()
    if ag not in AVALIADORES_AGENTES:
        raise KeyError(f"Agente desconhecido no Gateway: {agente}")
    now = time.time()
    if not forcar:
        hit = _CACHE.get(ag)
        if hit and (now - hit[0]) < CACHE_TTL_S:
            return hit[1]
    ctx_real = ctx if ctx is not None else coletar_contexto_global()
    res = AVALIADORES_AGENTES[ag](ctx_real, persistir=persistir)
    _CACHE[ag] = (time.time(), res)
    return res


def obter_maturidade_agente_salva(agente: str, max_age_s: float = 3600.0) -> dict[str, Any] | None:
    """Lê último snapshot persistido em `agente_maturidade`."""
    ag = str(agente or "").strip().lower()
    try:
        r = db.one(
            "SELECT agente, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
            "dimensoes_json, alavancas_json, calculado_em "
            "FROM agente_maturidade WHERE agente=?",
            (ag,),
        )
        if not r:
            return None
        if max_age_s <= 0 or (time.time() - float(r.get("calculado_em") or 0)) <= max_age_s:
            dims = json.loads(r.get("dimensoes_json") or "[]")
            alav = json.loads(r.get("alavancas_json") or "[]")
            nv = classificar_nivel(float(r.get("nota_pct") or 0))
            m_warn = sum(int(d.get("warn") or 0) for d in dims)
            m_bad = sum(int(d.get("bad") or 0) for d in dims)
            return {
                "agente": ag,
                "meta": _meta_para(ag),
                "prefixo": PREFIXOS_AGENTES.get(ag, ag[:3].upper()),
                "nivel_int": int(r.get("nivel_int") or 0),
                "nivel_float": float(r.get("nivel_float") or 0.0),
                "nivel_nome": str(nv["nome"]),
                "nivel": nv,
                "nivel_info": nv,
                "nota_pct": float(r.get("nota_pct") or 0.0),
                "metricas_ok": int(r.get("metricas_ok") or 0),
                "metricas_warn": m_warn,
                "metricas_bad": m_bad,
                "metricas_fail": m_bad,
                "total_metricas": int(r.get("total_metricas") or 100),
                "dimensoes": dims,
                "alavancas": alav,
                "pior_dimensao": min(dims, key=lambda x: x["nota_pct"]) if dims else None,
                "calculado_em": float(r.get("calculado_em") or 0.0),
            }
    except Exception:
        pass
    return None


def obter_maturidade_agente_resumo(
    agente: str,
    *,
    forcar: bool = False,
    ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Retorna resumo leve de um agente (banco se fresco e schema compatível; senão calcula)."""
    ag = str(agente or "").strip().lower()
    if ag not in AVALIADORES_AGENTES:
        raise KeyError(f"Agente desconhecido no Gateway: {agente}")
    dims_esp = DIMENSOES_POR_AGENTE.get(ag)
    if not forcar:
        salvo = obter_maturidade_agente_salva(ag, max_age_s=3600.0)
        if salvo is not None:
            dims = salvo.get("dimensoes") or []
            if (not dims_esp) or (dims and dims[0].get("id") == dims_esp[0]["id"]):
                return salvo
    cheio = calcular_maturidade_agente(ag, forcar=forcar, ctx=ctx)
    return {k: v for k, v in cheio.items() if k != "metricas"}


def obter_maturidade_agente_completa(
    agente: str,
    *,
    forcar: bool = False,
    ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Retorna todas as 100 métricas detalhadas do agente + histórico recente."""
    ag = str(agente or "").strip().lower()
    dados = calcular_maturidade_agente(ag, forcar=forcar, ctx=ctx)
    return {**dados, "historico": historico_agente(ag, limit=20)}


def ranking_agentes(
    *,
    forcar: bool = False,
    incluir_metricas: bool = False,
    ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Calcula ou lê o ranking de maturidade (0 a 5) de todos os 14 agentes do Gateway."""
    ctx_shared = ctx
    if (forcar or incluir_metricas) and ctx_shared is None:
        ctx_shared = coletar_contexto_global()

    itens: list[dict[str, Any]] = []
    for ag in ORDEM_AGENTES_GW:
        if incluir_metricas or forcar:
            r = calcular_maturidade_agente(ag, forcar=forcar, ctx=ctx_shared)
            item = r if incluir_metricas else {k: v for k, v in r.items() if k != "metricas"}
        else:
            salvo = obter_maturidade_agente_salva(ag, max_age_s=3600.0)
            dims_esp = DIMENSOES_POR_AGENTE.get(ag)
            fresco = bool(
                salvo
                and ((not dims_esp) or ((salvo.get("dimensoes") or [{}])[0].get("id") == dims_esp[0]["id"]))
            )
            if not fresco and ctx_shared is None:
                ctx_shared = coletar_contexto_global()
            item = obter_maturidade_agente_resumo(ag, forcar=False, ctx=ctx_shared)
        itens.append(item)

    itens.sort(key=lambda x: (-float(x.get("nota_pct") or 0.0), str(x.get("agente") or "")))
    media_pct = round(sum(float(x.get("nota_pct") or 0.0) for x in itens) / max(1, len(itens)), 1) if itens else 0.0
    media_nv = classificar_nivel(media_pct)
    return {
        "timestamp": time.time(),
        "total_agentes": len(itens),
        "total_metricas_por_agente": 100,
        "total_metricas_gateway": len(itens) * 100,
        "total_dimensoes_unicas": len(itens) * 10,
        "metricas_exclusivas_por_agente": True,
        "media_pct": media_pct,
        "media_nivel": media_nv,
        "escala": list(NIVEIS_MATURIDADE),
        "dimensoes_por_agente": {a: list(d) for a, d in DIMENSOES_POR_AGENTE.items()},
        "ranking": itens,
    }


def recalcular_todos_agentes(*, persistir: bool = True) -> dict[str, Any]:
    """Recalcula em lote (compartilhando 1 única coleta global) todos os 14 agentes × 100 métricas."""
    limpar_cache()
    ctx = coletar_contexto_global()
    itens = [calcular_maturidade_agente(ag, forcar=True, persistir=persistir, ctx=ctx) for ag in ORDEM_AGENTES_GW]
    itens.sort(key=lambda x: (-float(x.get("nota_pct") or 0.0), str(x.get("agente") or "")))
    media_pct = round(sum(float(x.get("nota_pct") or 0.0) for x in itens) / max(1, len(itens)), 1) if itens else 0.0
    return {
        "timestamp": time.time(),
        "total_agentes": len(itens),
        "total_metricas_por_agente": 100,
        "total_metricas_gateway": len(itens) * 100,
        "total_dimensoes_unicas": len(itens) * 10,
        "metricas_exclusivas_por_agente": True,
        "media_pct": media_pct,
        "media_nivel": classificar_nivel(media_pct),
        "escala": list(NIVEIS_MATURIDADE),
        "dimensoes_por_agente": {a: list(d) for a, d in DIMENSOES_POR_AGENTE.items()},
        "ranking": [{k: v for k, v in it.items() if k != "metricas"} for it in itens],
    }


def historico_agente(agente: str, limit: int = 30) -> list[dict[str, Any]]:
    ag = str(agente or "").strip().lower()
    return db.query(
        "SELECT nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em "
        "FROM agente_maturidade_hist WHERE agente=? ORDER BY calculado_em DESC LIMIT ?",
        (ag, max(1, min(int(limit), 100))),
    )


__all__ = [
    "AVALIADORES_AGENTES",
    "DIMENSOES_POR_AGENTE",
    "META_AGENTES",
    "ORDEM_AGENTES_GW",
    "PREFIXOS_AGENTES",
    "calcular_maturidade_agente",
    "coletar_contexto_global",
    "historico_agente",
    "limpar_cache",
    "obter_maturidade_agente_completa",
    "obter_maturidade_agente_resumo",
    "obter_maturidade_agente_salva",
    "ranking_agentes",
    "recalcular_todos_agentes",
]
