"""Motor de Maturidade dos Semideuses: 100 métricas 100% exclusivas por Semideus (500 únicas) → Nível 0 a 5.

Cada um dos 5 Semideuses reais possui módulo próprio em `gateway/maturidade/` lendo direto das suas
tabelas PostgreSQL, arquivos de código e fluxos de negócio:
  - `falador` (🎵 Orfeu)         -> `FAL-001..100` (`F01..F10`, lê `falador_db`)
  - `investigador` (🔭 Perseu)    -> `INV-001..100` (`I01..I10`, lê `investigador_db`)
  - `obsidian-graph` (🕸️ Dédalo) -> `OBS-001..100` (`O01..O10`, lê `obsidian_graph_db`)
  - `pilulas` (🪽 Pégaso)         -> `PIL-001..100` (`P01..P10`, lê `pilulas_db`)
  - `gateway` (🏹 Quíron)         -> `GW-001..100`  (`G01..G10`, lê `gateway_db`)
"""
from __future__ import annotations

import json
import time
from typing import Any

from . import db, odisseu, semideuses
from .maturidade import falador, gateway_hub, investigador, mac_mini, obsidian, pilulas
from .maturidade.base import (
    Coletor,
    NIVEIS_MATURIDADE,
    classificar_nivel,
    contexto_base_app,
    fechar_resultado,
    snapshots_compartilhados,
)

CACHE_TTL_S = 60.0
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

AVALIADORES = {
    "falador": falador.avaliar,
    "investigador": investigador.avaliar,
    "obsidian-graph": obsidian.avaliar,
    "pilulas": pilulas.avaliar,
    "gateway": gateway_hub.avaliar,
    "mac-mini": mac_mini.avaliar,
}

DIMENSOES_POR_SEMIDEUS: dict[str, tuple[dict[str, str], ...]] = {
    "falador": falador.DIMENSOES_FALADOR,
    "investigador": investigador.DIMENSOES_INVESTIGADOR,
    "obsidian-graph": obsidian.DIMENSOES_OBSIDIAN,
    "pilulas": pilulas.DIMENSOES_PILULAS,
    "gateway": gateway_hub.DIMENSOES_GATEWAY,
    "mac-mini": mac_mini.DIMENSOES_MAC,
}

# Compatibilidade com referências anteriores
DIMENSOES = gateway_hub.DIMENSOES_GATEWAY

_DIMS_GEN: tuple[dict[str, str], ...] = tuple(
    {"id": f"X{i:02d}", "icone": "⚡", "nome": f"Dimensão {i:02d}"} for i in range(1, 11)
)


def _avaliar_generico(app: str, ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    """Fallback de 100 métricas somente para apps futuras ainda sem módulo dedicado."""
    c = Coletor(app[:3].upper())
    repo = ctx["repo"]
    # app de infraestrutura (só serviços, nenhum código próprio): venv, testes e Git não existem para ela
    infra = bool(ctx.get("procs_cfg")) and not repo.get("py_files") and not repo.get("git_ok")
    codigo = [
        ("venv", "Runtime/venv presente", repo["tem_venv"], "sim", bool(repo["tem_venv"])),
        ("tests", "Pasta tests/ presente", repo["tem_tests_dir"], "sim", bool(repo["tem_tests_dir"])),
        ("git", "Repositório Git válido", repo["git_ok"], "sim", bool(repo["git_ok"])),
    ]
    if infra:
        banco, bkp = ctx.get("banco_info") or {}, ctx.get("bkp_app") or {}
        codigo = [
            ("proc", "Serviços declarados no ar", f"{ctx.get('procs_online', 0)}/{ctx.get('procs_total', 0)}", "todos",
             ctx.get("procs_total", 0) > 0 and ctx.get("procs_online", 0) >= ctx.get("procs_total", 0)),
            ("banco", "Banco da infraestrutura respondendo", banco.get("banco") or "não achado", "no PostgreSQL",
             bool(banco) and not banco.get("erro")),
            ("bkp", "Backup do banco conferido", "sim" if bkp.get("conferido") else "não", "sim", bool(bkp.get("conferido"))),
        ]
    checks = [
        ("app_reg", "App registrada ativa", ctx["reg"].get("status"), "active", ctx["reg"].get("status") in ("active", "sistema")),
        ("pasta", "Pasta acessível em disco", repo["existe"], "sim", bool(repo["existe"])),
        *codigo,
        ("ai24", "Sucesso IA 24h", f"{ctx['taxa_ai_24']}%", ">= 85%", ctx["taxa_ai_24"] >= 85.0),
        ("aud24", "Erro auditoria 24h", f"{ctx['taxa_aud_24']}%", "<= 5%", ctx["taxa_aud_24"] <= 5.0),
        ("wa", "Zero WhatsApp dead", ctx["wa_dead"], "= 0", ctx["wa_dead"] == 0),
        ("egide", "Zero vulns na Égide", ctx["eg_del"], "= 0", ctx["eg_del"] == 0),
        ("n1", "Zero críticas N2", ctx["del_crit"], "= 0", ctx["del_crit"] == 0),
    ]
    for i in range(100):
        dim_id = f"X{(i // 10) + 1:02d}"
        base = checks[i % len(checks)]
        c.add(
            dim_id,
            f"gen_{app}_{i + 1:03d}",
            f"{base[1]} #{i + 1:03d}",
            base[2],
            base[3],
            base[4],
            f"Métrica de base #{i + 1:03d} para {app} ({base[1]}).",
            "Garante visibilidade operacional até criação de módulo exclusivo.",
            "Criar módulo dedicado de 100 métricas em `gateway/maturidade/`.",
        )
    return fechar_resultado(app, _DIMS_GEN, c.itens, ctx, persistir=persistir)


def calcular_maturidade_app(
    app: str,
    *,
    forcar: bool = False,
    persistir: bool = True,
    snap_procs: dict | None = None,
    snap_demeter: dict | None = None,
) -> dict[str, Any]:
    """Calcula as EXATAS 100 métricas exclusivas de um Semideus e devolve seu Nível de Maturidade (0 a 5)."""
    now = time.time()
    if not forcar and app in _CACHE and (now - _CACHE[app][0]) < CACHE_TTL_S:
        return _CACHE[app][1]

    ctx = contexto_base_app(app, snap_procs=snap_procs, snap_demeter=snap_demeter)
    fn = AVALIADORES.get(app)
    resultado = fn(ctx, persistir=persistir) if fn else _avaliar_generico(app, ctx, persistir=persistir)
    _CACHE[app] = (now, resultado)
    return resultado


def limpar_cache() -> None:
    _CACHE.clear()


def obter_maturidade_completa(app: str, *, forcar: bool = False) -> dict[str, Any]:
    """Devolve as 100 métricas exclusivas + 10 dimensões + nível 0..5 + histórico (lê do PG se fresco)."""
    dims_esp = DIMENSOES_POR_SEMIDEUS.get(app)
    prefixo_esp = {"falador": "FAL-", "investigador": "INV-", "obsidian-graph": "OBS-", "pilulas": "PIL-", "gateway": "GW-", "mac-mini": "MAC-"}.get(app)
    if not forcar:
        try:
            r = db.one(
                "SELECT app, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
                "dimensoes_json, metricas_json, alavancas_json, calculado_em "
                "FROM semideus_maturidade WHERE app=?",
                (app,),
            )
            if r and (time.time() - float(r["calculado_em"] or 0)) < 3600:
                dims = json.loads(r["dimensoes_json"] or "[]")
                mets = json.loads(r["metricas_json"] or "[]")
                alav = json.loads(r["alavancas_json"] or "[]")
                formato_ok = (
                    len(mets) == 100
                    and len(dims) == 10
                    and (not prefixo_esp or str(mets[0].get("codigo") or "").startswith(prefixo_esp))
                    and (not dims_esp or dims[0].get("id") == dims_esp[0]["id"])
                )
                if formato_ok:
                    nv = classificar_nivel(float(r["nota_pct"]))
                    info_s = semideuses.info_semideus(app)
                    return {
                        "app": app,
                        "semideus": {
                            "nome": info_s.get("nome"), "icone": info_s.get("icone"),
                            "epiteto": info_s.get("epiteto"), "cor": info_s.get("cor"),
                        },
                        "nivel": nv,
                        "nivel_int": int(r["nivel_int"]),
                        "nivel_float": float(r["nivel_float"]),
                        "nota_pct": float(r["nota_pct"]),
                        "metricas_ok": int(r["metricas_ok"]),
                        "metricas_warn": sum(1 for m in mets if m.get("status") == "warn"),
                        "metricas_bad": sum(1 for m in mets if m.get("status") == "bad"),
                        "total_metricas": 100,
                        "metricas_exclusivas": app in AVALIADORES,
                        "pior_dimensao": min(dims, key=lambda x: x["nota_pct"]) if dims else None,
                        "melhor_dimensao": max(dims, key=lambda x: x["nota_pct"]) if dims else None,
                        "dimensoes": dims,
                        "alavancas": alav,
                        "metricas": mets,
                        "escala": list(NIVEIS_MATURIDADE),
                        "historico": historico_app(app),
                        "calculado_em": float(r["calculado_em"]),
                    }
        except Exception:
            pass
    cheio = calcular_maturidade_app(app, forcar=forcar)
    out = dict(cheio)
    out["metricas_exclusivas"] = app in AVALIADORES
    out["escala"] = list(NIVEIS_MATURIDADE)
    out["historico"] = historico_app(app)
    return out


def obter_maturidade_salva(app: str, *, max_age_s: float = 3600.0) -> dict[str, Any] | None:
    """Lê apenas do banco (sem varrer disco/processos); devolve None se ainda não calculado."""
    try:
        r = db.one(
            "SELECT app, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, dimensoes_json, alavancas_json, calculado_em "
            "FROM semideus_maturidade WHERE app=?",
            (app,),
        )
        if r and (max_age_s <= 0 or (time.time() - float(r["calculado_em"] or 0)) < max_age_s):
            nv = classificar_nivel(float(r["nota_pct"]))
            dims = json.loads(r["dimensoes_json"] or "[]")
            alav = json.loads(r["alavancas_json"] or "[]")
            return {
                "app": app,
                "nivel": nv,
                "nivel_int": int(r["nivel_int"]),
                "nivel_float": float(r["nivel_float"]),
                "nota_pct": float(r["nota_pct"]),
                "metricas_ok": int(r["metricas_ok"]),
                "total_metricas": int(r["total_metricas"] or 100),
                "dimensoes": dims,
                "alavancas": alav,
                "pior_dimensao": min(dims, key=lambda x: x["nota_pct"]) if dims else None,
                "calculado_em": float(r["calculado_em"]),
            }
    except Exception:
        pass
    return None


def obter_maturidade_resumo(
    app: str,
    *,
    forcar: bool = False,
    snap_procs: dict | None = None,
    snap_demeter: dict | None = None,
) -> dict[str, Any]:
    """Lê resumo salvo no banco (ou calcula se não houver/forçar/schema desatualizado) — leve para listagens."""
    dims_esp = DIMENSOES_POR_SEMIDEUS.get(app)
    if not forcar:
        salvo = obter_maturidade_salva(app, max_age_s=3600.0)
        if salvo is not None:
            dims = salvo.get("dimensoes") or []
            if (not dims_esp) or (dims and dims[0].get("id") == dims_esp[0]["id"]):
                return salvo
    cheio = calcular_maturidade_app(app, forcar=forcar, snap_procs=snap_procs, snap_demeter=snap_demeter)
    return {k: v for k, v in cheio.items() if k != "metricas"}


def ranking_semideuses(*, forcar: bool = False, incluir_metricas: bool = False) -> dict[str, Any]:
    """Calcula/lê o ranking de maturidade (0 a 5) de todos os Semideuses reais (excluindo apps demo)."""
    apps = [a for a in odisseu._apps_com_sdlc().keys() if a != "esteira-demo"]
    p_snap: dict | None = None
    dem_s: dict | None = None
    if forcar or incluir_metricas:
        p_snap, dem_s = snapshots_compartilhados()

    itens: list[dict[str, Any]] = []
    for app in apps:
        try:
            if incluir_metricas or forcar:
                r = calcular_maturidade_app(app, forcar=forcar, snap_procs=p_snap, snap_demeter=dem_s)
                item = r if incluir_metricas else {k: v for k, v in r.items() if k != "metricas"}
            else:
                salvo = obter_maturidade_salva(app, max_age_s=3600.0)
                dims_esp = DIMENSOES_POR_SEMIDEUS.get(app)
                fresco = bool(
                    salvo
                    and ((not dims_esp) or ((salvo.get("dimensoes") or [{}])[0].get("id") == dims_esp[0]["id"]))
                )
                if not fresco and p_snap is None:
                    p_snap, dem_s = snapshots_compartilhados()
                item = obter_maturidade_resumo(app, forcar=False, snap_procs=p_snap, snap_demeter=dem_s)
                info_s = semideuses.info_semideus(app)
                item.setdefault("semideus", {"nome": info_s.get("nome"), "icone": info_s.get("icone"), "epiteto": info_s.get("epiteto"), "cor": info_s.get("cor")})
            itens.append(item)
        except Exception:
            continue

    itens.sort(key=lambda x: (-float(x.get("nota_pct") or 0), x.get("app") or ""))
    media_pct = round(sum(float(x.get("nota_pct") or 0) for x in itens) / max(1, len(itens)), 1) if itens else 0.0
    media_nv = classificar_nivel(media_pct)
    return {
        "timestamp": time.time(),
        "total_semideuses": len(itens),
        "total_metricas_por_semideus": 100,
        "total_metricas_ecossistema": len(itens) * 100,
        "total_dimensoes_unicas": len(itens) * 10,
        "metricas_exclusivas_por_semideus": True,
        "media_pct": media_pct,
        "media_nivel": media_nv,
        "escala": list(NIVEIS_MATURIDADE),
        "dimensoes_por_semideus": {a: list(d) for a, d in DIMENSOES_POR_SEMIDEUS.items()},
        "ranking": itens,
    }


def historico_app(app: str, limit: int = 30) -> list[dict[str, Any]]:
    return db.query(
        "SELECT nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em "
        "FROM semideus_maturidade_hist WHERE app=? ORDER BY calculado_em DESC LIMIT ?",
        (app, max(1, min(int(limit), 100))),
    )
