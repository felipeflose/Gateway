"""Base compartilhada para Maturidade 0–5 dos 14 Agentes do Gateway (1.400 métricas exclusivas)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from .. import arquimedes, db, demeter, egide, hestia, macmem, panteao, playbooks, procs, prometeu
from ..maturidade.base import NIVEIS_MATURIDADE, classificar_nivel, metrica, porta_aberta

ORDEM_AGENTES_GW: tuple[str, ...] = (
    "olimpo",
    "cerbero",
    "odisseu",
    "atlas",
    "hestia",
    "egide",
    "hermes",
    "prometeu",
    "argos",
    "mnemosine",
    "nemesis",
    "arquimedes",
    "demeter",
    "socrates",
)

PREFIXOS_AGENTES: dict[str, str] = {
    "olimpo": "OLI",
    "cerbero": "CER",
    "odisseu": "ODI",
    "atlas": "ATL",
    "hestia": "HES",
    "egide": "EGI",
    "hermes": "HER",
    "prometeu": "PRO",
    "argos": "ARG",
    "mnemosine": "MNE",
    "nemesis": "NEM",
    "arquimedes": "ARQ",
    "demeter": "DEM",
    "socrates": "SOC",
    "jano": "JAN",
    "caronte": "CAR",
}

META_AGENTES: dict[str, dict[str, Any]] = {
    "olimpo": {
        "id": "olimpo",
        "nome": "Olimpo",
        "icone": "👑",
        "epiteto": "Agente Master Orquestrador",
        "dominio": "Comando Unificado (Painel + OpenBot + Panteão)",
        "prioridade": 1,
        "cor": "#eab308",
        "n2_nome": "Conselho N2",
        "n2_icone": "⚖️",
        "prefixo": "OLI",
    }
}
for _ag_id in panteao.ORDEM_PANTEAO:
    _m = dict(panteao.PANTEAO[_ag_id])
    _m["prefixo"] = PREFIXOS_AGENTES[_ag_id]
    META_AGENTES[_ag_id] = _m


class AgenteColetor:
    """Coletor tipado para garantir exatas 100 métricas e prefixo único do agente."""

    def __init__(self, agente: str) -> None:
        self.agente = agente
        self.prefixo = PREFIXOS_AGENTES[agente]
        self.itens: list[dict[str, Any]] = []

    def add(
        self,
        dim: str,
        mid: str,
        nome: str,
        val: Any,
        meta: str,
        ok: bool,
        oqe: str,
        pqi: str,
        cs: str,
        nv: int = 2,
        warn: bool = False,
    ) -> None:
        self.itens.append(
            metrica(
                self.prefixo,
                len(self.itens) + 1,
                dim,
                mid,
                nome,
                val,
                meta,
                ok,
                oqe,
                pqi,
                cs,
                nivel_exigido=nv,
                warn=warn,
            )
        )


def _modelos_volume_rapido() -> list[str]:
    """Lista modelos disponíveis rapidamente sem chamar HTTP Ollama (evita timeout em carga)."""
    nomes: set[str] = set()
    try:
        for r in db.query("SELECT DISTINCT nome FROM modelos WHERE COALESCE(nome,'') != ''"):
            nomes.add(str(r["nome"]).strip())
    except Exception:
        pass
    try:
        for r in db.query("SELECT DISTINCT model FROM ai_tasks WHERE created_at >= ? AND COALESCE(model,'') != ''", (time.time() - 7 * 86400,)):
            nomes.add(str(r["model"]).strip())
    except Exception:
        pass
    return sorted(nomes)


def _texto_arq(pasta: Path, rel: str) -> str:
    f = pasta / rel
    if not f.is_file():
        return ""
    try:
        return f.read_text(errors="ignore")
    except OSError:
        return ""


def coletar_contexto_global(
    *,
    snap_jobs: list[dict[str, Any]] | None = None,
    snap_demeter: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Coleta UMA ÚNICA VEZ todo o estado de `gateway_db` e sistema (< 0.4s) para alimentar os 14 agentes."""
    now = time.time()
    c24, c7d = now - 86400, now - 7 * 86400
    pasta_gw = Path(__file__).resolve().parents[2]

    try:
        mem = macmem.estado()
    except Exception:
        mem = {"livre_gb": 5.0, "swap_gb": 2.0, "total_gb": 16.0, "nivel": 0}
    try:
        vol_mod = hestia.espaco_modelos_ollama() or {}
    except Exception:
        vol_mod = {}
    try:
        ssd_s = hestia.coletar_saude() or {}
    except Exception:
        ssd_s = {}
    dem_s = snap_demeter
    if dem_s is None:
        try:
            dem_s = demeter.coletar_saude() or {}
        except Exception:
            dem_s = {}
    try:
        eg_s = egide.coletar_saude() or {}
    except Exception:
        eg_s = {}
    try:
        n2_st = arquimedes.status_n2_offline() or {}
    except Exception:
        n2_st = {}
    arq_s = db.kv_get("arquimedes_ultima_avaliacao") or arquimedes.mapa_arquitetura() or {}
    if snap_jobs is not None:
        jobs_list = list(snap_jobs)
    else:
        try:
            jobs_list = procs.launchd_jobs() or []
        except Exception:
            jobs_list = []
    jobs_map = {str(j["label"]): j for j in jobs_list if isinstance(j, dict) and j.get("label")}

    try:
        # listar_playbooks() não traz o `conteudo`, e é ele que os medidores conferem
        pbs_map = {str(p["agente"]): playbooks.ler_playbook(p["agente"]) for p in (playbooks.listar_playbooks() or []) if p.get("agente")}
    except Exception:
        pbs_map = {}

    armas_kv = (db.kv_get(prometeu.KV_ARMAS_AGENTES) or {}).get("agentes") or {}
    esc_prom = db.kv_get(prometeu.KV_ESCOLHA) or {}
    modelos_vol = _modelos_volume_rapido()

    # Agregações leves em gateway_db (reutilizadas pelos 14 agentes)
    pa_por_ag: dict[str, dict[str, int]] = {}
    # Erro só conta nas últimas 24 h, como dizem as métricas "zero erros (24h)"; o resto é o histórico inteiro.
    for r in db.query("SELECT agente, status, COUNT(*) AS n FROM panteao_acoes WHERE status != 'erro' OR criado_em >= ? "
                      "GROUP BY agente, status", (c24,)):
        ag = str(r.get("agente") or "")
        st = str(r.get("status") or "")
        d = pa_por_ag.setdefault(ag, {"total": 0, "autocura": 0, "delegado": 0, "erro": 0})
        n = int(r.get("n") or 0)
        d["total"] += n
        if st in ("autocura", "tratado"):
            d["autocura"] += n
        elif st == "delegado":
            d["delegado"] += n
        elif st == "erro":
            d["erro"] += n

    del_por_ag: dict[str, dict[str, int]] = {}
    for r in db.query("SELECT origem, status, prioridade, COUNT(*) AS n FROM atlas_delegacoes GROUP BY origem, status, prioridade"):
        og = str(r.get("origem") or "")
        st = str(r.get("status") or "")
        pr = str(r.get("prioridade") or "")
        d = del_por_ag.setdefault(og, {"total": 0, "pend": 0, "conc": 0, "rej": 0, "crit_pend": 0})
        n = int(r.get("n") or 0)
        d["total"] += n
        if st in ("pendente", "em_andamento"):
            d["pend"] += n
            if pr == "critica":
                d["crit_pend"] += n
        elif st == "concluida":
            d["conc"] += n
        elif st == "rejeitada":
            d["rej"] += n

    ai_cat_24: dict[str, dict[str, int]] = {}
    for r in db.query(
        "SELECT COALESCE(category, app) AS cat, "
        "COUNT(*) AS tot, "
        "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "SUM(CASE WHEN COALESCE(error,'') LIKE '%timed out%' OR COALESCE(error,'') LIKE '%timeout%' THEN 1 ELSE 0 END) AS to_n "
        "FROM ai_tasks WHERE created_at>=? AND status IN ('completed','failed','error','cancelled') "
        "GROUP BY COALESCE(category, app)",
        (c24,),
    ):
        ai_cat_24[str(r.get("cat") or "")] = {
            "tot": int(r.get("tot") or 0),
            "ok": int(r.get("ok") or 0),
            "to_n": int(r.get("to_n") or 0),
        }

    ai_glob_24 = db.one(
        "SELECT COUNT(*) AS tot, "
        "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "SUM(CASE WHEN COALESCE(error,'') LIKE '%timed out%' OR COALESCE(error,'') LIKE '%timeout%' THEN 1 ELSE 0 END) AS to_n "
        "FROM ai_tasks WHERE created_at>=? AND status IN ('completed','failed','error','cancelled')",
        (c24,),
    ) or {}
    ai_glob_7 = db.one(
        "SELECT COUNT(*) AS tot, SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "AVG(CASE WHEN duration_s IS NOT NULL THEN duration_s END) AS dur, "
        "AVG(CASE WHEN started_at IS NOT NULL THEN started_at - created_at END) AS esp "
        "FROM ai_tasks WHERE created_at>=? AND status IN ('completed','failed','error','cancelled')",
        (c7d,),
    ) or {}

    aud_24 = db.one(
        "SELECT COUNT(*) AS tot, SUM(CASE WHEN status IN ('erro','error','failed') THEN 1 ELSE 0 END) AS err, "
        "SUM(CASE WHEN status='denied' THEN 1 ELSE 0 END) AS den, "
        "AVG(CASE WHEN latency_ms IS NOT NULL AND COALESCE(module,'')!='ai' THEN latency_ms END) AS lat "
        "FROM audit_events WHERE ts>=?",
        (c24,),
    ) or {}
    aud_7 = db.one("SELECT COUNT(*) AS tot, SUM(CASE WHEN status IN ('erro','error','failed') THEN 1 ELSE 0 END) AS err FROM audit_events WHERE ts>=?", (c7d,)) or {}

    return {
        "now": now,
        "c24": c24,
        "c7d": c7d,
        "pasta": pasta_gw,
        "mem": mem,
        "vol_mod": vol_mod,
        "ssd_s": ssd_s,
        "dem_s": dem_s,
        "eg_s": eg_s,
        "n2_st": n2_st,
        "arq_s": arq_s,
        "jobs_map": jobs_map,
        "playbooks": pbs_map,
        "armas_kv": armas_kv,
        "esc_prom": esc_prom,
        "modelos_vol": modelos_vol,
        "pa_por_ag": pa_por_ag,
        "del_por_ag": del_por_ag,
        "ai_cat_24": ai_cat_24,
        "ai_glob_24": ai_glob_24,
        "ai_glob_7": ai_glob_7,
        "aud_24": aud_24,
        "aud_7": aud_7,
        "panteao_ativo": panteao.ativo(),
        "port_3050": porta_aberta(3050) or bool((jobs_map.get("com.flose.gateway") or {}).get("pid")),
    }


def comum_agente(ctx: dict[str, Any], agente: str) -> dict[str, Any]:
    """Resumo pronto do agente (playbook, arma, ações N1, delegações N2, pause, ia24h, testes/doc)."""
    pa = ctx["pa_por_ag"].get(agente, {"total": 0, "autocura": 0, "delegado": 0, "erro": 0})
    dl = ctx["del_por_ag"].get(agente, {"total": 0, "pend": 0, "conc": 0, "rej": 0, "crit_pend": 0})
    ai = ctx["ai_cat_24"].get(agente, {"tot": 0, "ok": 0, "to_n": 0})
    pb = ctx["playbooks"].get(agente) or {}
    arma = (ctx["armas_kv"].get(agente) or {})
    mod_arma = str(arma.get("modelo") or ctx["esc_prom"].get("modelo_guardioes") or "")
    quarentena = set(ctx["esc_prom"].get("quarentena") or [])
    pausado = bool(panteao.pausado(agente)) if agente != "olimpo" else False
    sol_base = pa["autocura"] + pa["delegado"]
    taxa_n1 = round(pa["autocura"] / sol_base * 100, 1) if sol_base else 100.0
    n2_base = dl["conc"] + dl["pend"]
    taxa_n2 = round(dl["conc"] / n2_base * 100, 1) if n2_base else 100.0
    ai_ok_pct = round(ai["ok"] / ai["tot"] * 100, 1) if ai["tot"] else 100.0
    ai_to_pct = round(ai["to_n"] / ai["tot"] * 100, 1) if ai["tot"] else 0.0
    pasta: Path = ctx["pasta"]
    doc_upper = pasta / "docs" / f"{agente.upper()}.md"
    mod_py = pasta / "gateway" / f"{agente}.py"
    pb_ok = int(pb.get("tamanho_chars") or len(str(pb.get("conteudo") or ""))) >= 100
    return {
        "pa": pa,
        "dl": dl,
        "ai": ai,
        "pb": pb,
        "pb_ok": pb_ok,
        "arma": arma,
        "mod_arma": mod_arma,
        "arma_ok": bool(mod_arma) and (mod_arma not in quarentena),
        "pausado": pausado,
        "taxa_n1": taxa_n1,
        "taxa_n2": taxa_n2,
        "ai_ok_pct": ai_ok_pct,
        "ai_to_pct": ai_to_pct,
        "doc_ok": doc_upper.is_file(),
        "mod_ok": mod_py.is_file(),
        "mod_src": _texto_arq(pasta, f"gateway/{agente}.py"),
    }


def fechar_resultado_agente(
    agente: str,
    dimensoes_meta: tuple[dict[str, str], ...],
    metricas: list[dict[str, Any]],
    ctx: dict[str, Any],
    *,
    persistir: bool = True,
) -> dict[str, Any]:
    """Valida exatas 100 métricas (10×10), calcula nível 0..5, top alavancas e persiste no PG."""
    assert len(dimensoes_meta) == 10, f"Esperado 10 dimensões para {agente}, obtido {len(dimensoes_meta)}"
    assert len(metricas) == 100, f"Esperado 100 métricas para {agente}, obtido {len(metricas)}"
    assert len({m["id"] for m in metricas}) == 100, f"IDs duplicados em {agente}"
    assert len({m["nome"] for m in metricas}) == 100, f"Nomes duplicados em {agente}"

    dim_out: list[dict[str, Any]] = []
    for dm in dimensoes_meta:
        did = dm["id"]
        itens_d = [m for m in metricas if m["dimensao"] == did]
        pts_d = sum(float(m["pontos"]) for m in itens_d)
        ok_d = sum(1 for m in itens_d if m["ok"])
        pct_d = round(pts_d / max(1, len(itens_d)) * 100.0, 1)
        dim_out.append({
            **dm,
            "total": len(itens_d),
            "ok": ok_d,
            "warn": sum(1 for m in itens_d if m["status"] == "warn"),
            "bad": sum(1 for m in itens_d if m["status"] == "bad"),
            "nota_pct": pct_d,
            "nivel_float": round(pct_d / 20.0, 2),
        })

    pontos_tot = sum(float(m["pontos"]) for m in metricas)
    metricas_ok = sum(1 for m in metricas if m["ok"])
    nota_pct = round(pontos_tot / 100.0 * 100.0, 1)
    nv = classificar_nivel(nota_pct)

    falhando = [m for m in metricas if not m["ok"]]
    falhando.sort(key=lambda m: (0 if m["status"] == "bad" else 1, m["nivel_exigido"], m["codigo"]))
    alavancas = [
        {
            "codigo": m["codigo"],
            "dimensao": m["dimensao"],
            "nome": m["nome"],
            "valor": m["valor"],
            "meta": m["meta"],
            "como_subir": m["como_subir"],
        }
        for m in falhando[:8]
    ]

    meta = META_AGENTES[agente]
    now = float(ctx["now"])
    res: dict[str, Any] = {
        "agente": agente,
        "prefixo": meta.get("prefixo"),
        "meta": {
            "id": agente,
            "nome": meta.get("nome"),
            "icone": meta.get("icone"),
            "epiteto": meta.get("epiteto"),
            "cor": meta.get("cor"),
            "n2_nome": meta.get("n2_nome"),
            "n2_icone": meta.get("n2_icone"),
            "prioridade": meta.get("prioridade"),
            "dominio": meta.get("dominio"),
            "prefixo": meta.get("prefixo"),
        },
        "nivel": nv,
        "nivel_info": nv,
        "nivel_nome": nv["nome"],
        "nivel_int": nv["nivel_int"],
        "nivel_float": nv["nivel_float"],
        "nota_pct": nota_pct,
        "metricas_ok": metricas_ok,
        "metricas_warn": sum(1 for m in metricas if m["status"] == "warn"),
        "metricas_bad": sum(1 for m in metricas if m["status"] == "bad"),
        "metricas_fail": sum(1 for m in metricas if m["status"] == "bad"),
        "total_metricas": 100,
        "pior_dimensao": min(dim_out, key=lambda x: x["nota_pct"]),
        "melhor_dimensao": max(dim_out, key=lambda x: x["nota_pct"]),
        "dimensoes": dim_out,
        "alavancas": alavancas,
        "metricas": metricas,
        "calculado_em": now,
    }

    if persistir:
        try:
            db.execute(
                "INSERT OR REPLACE INTO agente_maturidade("
                "agente, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
                "dimensoes_json, metricas_json, alavancas_json, calculado_em) "
                "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    agente, nv["nivel_int"], nv["nivel_float"], nota_pct, metricas_ok, 100,
                    json.dumps(dim_out, ensure_ascii=False),
                    json.dumps(metricas, ensure_ascii=False),
                    json.dumps(alavancas, ensure_ascii=False),
                    now,
                ),
            )
            ult_h = db.one(
                "SELECT nota_pct, nivel_int, calculado_em FROM agente_maturidade_hist WHERE agente=? ORDER BY calculado_em DESC LIMIT 1",
                (agente,),
            )
            if (not ult_h) or abs(float(ult_h["nota_pct"]) - nota_pct) >= 0.5 or int(ult_h["nivel_int"]) != nv["nivel_int"] or (now - float(ult_h["calculado_em"])) >= 3600:
                db.execute(
                    "INSERT INTO agente_maturidade_hist(agente, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em) "
                    "VALUES(?, ?, ?, ?, ?, ?)",
                    (agente, nv["nivel_int"], nv["nivel_float"], nota_pct, metricas_ok, now),
                )
        except Exception:
            pass
    return res
