"""Ω vivo: toda métrica nova com meta entra na nota do agente dono (Felipe, 25/12/2026).

Não há lista de métricas aqui, só de FONTES: o que uma fonte ganhar amanhã entra sozinho. Cada item é
(dono, id, nome, valor, meta, pontos). `pontos` None = sem meta ou sem dado: aparece em `fora`, não dá nem tira nota.
Arquivo novo com `def metricas…` precisa estar em FONTES ou em SEM_NOTA (tests/test_omega_vivo.py cobra).
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Callable

from . import db, resultado, talos
from .maturidade.base import classificar_nivel

log = logging.getLogger("gateway.omega")

PONTOS = {"verde": 1.0, "amarelo": 0.5, "vermelho": 0.0}


def _resultado() -> list[dict]:
    """A última foto das métricas de resultado (o Gateway mede a cada 15 min; aqui não mede nem cobra)."""
    foto = db.kv_get(resultado.KV_FOTO) or {}
    return [{"dono": x["app"], "id": x["id"], "nome": x["nome"], "valor": x.get("texto") or x.get("valor"),
             "meta": x.get("meta_texto") or f"{x['sinal']} {x['meta']}", "pontos": PONTOS.get(x.get("semaforo"))}
            for g in foto.get("semideuses") or [] for x in g.get("metricas") or []]


def _talos() -> list[dict]:
    """Medidas ao vivo do Talos que a régua de 100 (maturidade/mac_mini.py) ainda não usa."""
    usadas = (Path(__file__).parent / "maturidade" / "mac_mini.py").read_text(encoding="utf-8")
    return [{"dono": talos.APP, "id": x["id"], "nome": x["nome"], "valor": x["valor"], "meta": x["meta"],
             "pontos": 1.0 if x["ok"] else 0.0}
            for x in talos.todas(time.time()) if f'"{x["id"]}"' not in usadas]


def _esteira() -> list[dict]:
    """Taxa de erro da esteira nas últimas 24 h."""
    from sdlc import sdlc_painel
    m = sdlc_painel.taxa_de_erro()
    return [{"dono": "gateway", "id": "esteira_erro_pct", "nome": "Erros da esteira (24 h)", "valor": m["pct"],
             "meta": f"<= {m['meta']}%", "pontos": None if m["pct"] is None else float(m["pct"] <= m["meta"])}]


def _prometeu() -> list[dict]:
    """O que o Prometeu entrega: modelos provados, provas que quebram e há quanto tempo nada é provado."""
    n = {r["status"]: r["n"] for r in db.query("SELECT status, COUNT(*) AS n FROM garimpo GROUP BY status")}
    feitos, erro = n.get("mantido", 0) + n.get("apagado", 0), n.get("erro", 0)
    cabem = sum(v for k, v in n.items() if k != "grande_demais")
    u = (db.one("SELECT MAX(finished_at) AS t FROM ai_tasks WHERE status='completed' "
                "AND category IN ('prometeu_arena','prova_codigo')") or {}).get("t")

    def item(id_, nome, valor, sinal, meta, un):
        pontos = None if valor is None else float(valor >= meta if sinal == ">=" else valor <= meta)
        return {"dono": "prometeu", "id": id_, "nome": nome, "valor": valor, "meta": f"{sinal} {meta}{un}", "pontos": pontos}

    return [
        item("prom_cobertura_pct", "Modelos que cabem no Mac já provados",
             round(100 * feitos / cabem, 1) if cabem else None, ">=", 90, "%"),
        item("prom_erro_prova_pct", "Modelos cuja prova quebrou",
             round(100 * erro / (feitos + erro), 1) if feitos + erro else None, "<=", 10, "%"),
        item("prom_horas_sem_prova", "Horas desde a última prova concluída",
             round((time.time() - u) / 3600, 1) if u else None, "<=", 24, " h"),
    ]


FONTES: dict[str, Callable[[], list[dict]]] = {"resultado": _resultado, "talos": _talos, "esteira": _esteira,
                                               "prometeu": _prometeu}

# Onde há `def metricas…` e o motivo de não ser fonte própria.
SEM_NOTA = {
    "controle": "400 contagens sem meta",
    "horai": "contagens sem meta",
    "viagem": "tempos sem meta",
    "quiron_memoria": "entra pelo Talos",
    "talos": "é a fonte `talos`",
    "atlas": "já na régua do Atlas",
    "cerbero": "já na régua do Cérbero",
    "iris": "já na régua da Íris",
    "odisseu": "já na régua do Odisseu",
    "semideuses": "já na régua dos semideuses",
    "panteao": "leitura das próprias notas",
}


def novas() -> list[dict]:
    """Todas as métricas das fontes. Fonte que quebra é registrada e fica de fora, sem valer zero."""
    saida: list[dict] = []
    for nome, fonte in FONTES.items():
        try:
            saida += fonte()
        except Exception:
            log.exception("Ω vivo: a fonte %s falhou", nome)
    return saida


def aplicar(ent: dict[str, Any], res: dict[str, Any], itens: list[dict]) -> dict[str, Any]:
    """Devolve o resultado do agente com as métricas novas dele somadas à nota. Não altera `res`."""
    meus = [x for x in itens if x["dono"] == ent["id"] and x["pontos"] is not None]
    if not meus:
        return res
    pref = res.get("prefixo") or ent["prefixo"]
    dim = f"{pref}-VIVO"
    mets = list(res.get("metricas") or [])
    extras = [{"codigo": f"{pref}-V-{x['id']}", "dimensao": dim, "nome": x["nome"], "valor": str(x["valor"]),
               "meta": str(x["meta"]), "pontos": x["pontos"], "ok": x["pontos"] == 1.0,
               "status": "ok" if x["pontos"] == 1.0 else "warn" if x["pontos"] else "bad",
               "como_subir": "Levar a medida até a meta."} for x in meus]
    soma = sum(x["pontos"] for x in extras)
    # a nota antiga vale pelas métricas antigas: há avaliador que não é a média simples dos pontos
    nota = round((float(res["nota_pct"]) * len(mets) + soma * 100.0) / (len(mets) + len(extras)), 1)
    ok = sum(1 for x in extras if x["ok"])
    return {**res, "nota_pct": nota, "nivel": classificar_nivel(nota), "nivel_int": classificar_nivel(nota)["nivel_int"],
            "nivel_float": classificar_nivel(nota)["nivel_float"], "metricas": mets + extras,
            "total_metricas": len(mets) + len(extras), "metricas_ok": int(res.get("metricas_ok") or 0) + ok,
            "dimensoes": list(res.get("dimensoes") or []) + [
                {"id": dim, "icone": "🌱", "nome": "Métricas novas", "total": len(extras), "ok": ok,
                 "warn": sum(1 for x in extras if x["status"] == "warn"),
                 "bad": sum(1 for x in extras if x["status"] == "bad"),
                 "nota_pct": round(soma / len(extras) * 100.0, 1)}]}
