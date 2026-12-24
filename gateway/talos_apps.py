"""O Talos desliga apps para caber um modelo pesado e religa depois (Felipe, 23/12/2026: "talos pode derrubar sem dó").

O que há para fazer mora no Jira e no banco, então desligar não perde nada. PostgreSQL, Gateway, WhatsApp do Gateway e
Ollama nunca saem: a lista é de serviços, não de apps. Para parar com isto: kv `talos_apps_pausado` = true (ele religa).
App que o Felipe quer sempre de pé: kv `talos_apps_manter` = lista de nomes (24/12: "os vídeos podem esperar").
"""
from __future__ import annotations

import re

from . import db, procs, talos

SENTINELAS = ("com.flose.falador-watchdog", "com.flose.falador-autoheal")   # religam os outros: caem primeiro
APPS = (("obsidian-graph", ("com.flose.obsidian-flask",)),
        ("investigador", ("com.flose.investigador", "com.flose.investigador-painel")),
        ("infra-dados", ("com.flose.openmetadata", "sh.brew.opensearch")),
        ("falador", ("com.flose.falador",)))
CHAVE, PAUSADO, MANTER = "talos_apps_desligados", "talos_apps_pausado", "talos_apps_manter"
CALMA_S = 300
_PESADO = re.compile(r":(1[0-9]|[2-9][0-9])b")


def _tarefas(q):
    with q._lock:
        return list(q._heap) + ([q._active] if q._active else [])


def _esperando(q):
    """As que não couberam: a fila anotou quanto o modelo precisa."""
    return [t for t in _tarefas(q) if float(t.meta.get("precisa_gb") or 0) > q.GRANDE_GB]


def _tem_pesado(q):
    """Modelo pesado esperando ou rodando: enquanto houver, nada religa."""
    return bool(_esperando(q)) or any(_PESADO.search(getattr(t, "model", "") or "") for t in _tarefas(q))


def _mantidos() -> set[str]:
    return set(db.kv_get(MANTER) or [])


def _ligados():
    return {j["label"] for j in procs.launchd_jobs() if j["loaded"]}


def liberar(donos=frozenset()) -> list[str]:
    """Derruba o que está ligado da lista, menos o app que pediu o modelo. Devolve os nomes (vazio: não havia o quê)."""
    if db.kv_get(PAUSADO):
        return []
    ligados, poupados = _ligados(), set(donos) | _mantidos()
    alvos = [("vigias", x) for x in SENTINELAS if x in ligados]
    alvos += [(app, x) for app, labels in APPS if app not in poupados for x in labels if x in ligados]
    feitos = [(app, x) for app, x in alvos if procs.job_stop(x)["ok"]]
    if feitos:
        estado = db.kv_get(CHAVE) or {"labels": []}
        estado["labels"] += [x for _, x in feitos if x not in estado["labels"]]
        estado["vazio_desde"] = None
        db.kv_set(CHAVE, estado)
    return list(dict.fromkeys(app for app, _ in feitos))


def _anotar(acao, porque, mem, agora):
    talos.registrar("regra", "modelo_pesado", acao, porque, porque, mem, agora)


def ajustar(q, agora, mem):
    estado = db.kv_get(CHAVE)
    if not estado:
        esperando = _esperando(q)
        if not esperando or mem["livre_gb"] >= max(float(t.meta["precisa_gb"]) for t in esperando):
            return None
        nomes = liberar({t.app for t in esperando})
        if not nomes:
            return None
        _anotar("desligar_apps", f"desliguei {', '.join(nomes)} para caber um modelo pesado", mem, agora)
        return "desligou"
    mantidos = {x for app, labels in APPS if app in _mantidos() for x in labels}
    for x in [x for x in estado["labels"] if x in mantidos]:     # entrou na lista com o app já desligado
        procs.job_start(x)
        estado["labels"].remove(x)
    pausado, calmo = bool(db.kv_get(PAUSADO)), not _tem_pesado(q)
    estado["vazio_desde"] = (estado.get("vazio_desde") or agora) if calmo else None
    db.kv_set(CHAVE, estado)
    if not pausado and (not calmo or agora - estado["vazio_desde"] < CALMA_S):
        ligados = _ligados()
        for x in estado["labels"]:
            if x in ligados:
                procs.job_stop(x)
        return None
    for x in reversed(estado["labels"]):
        procs.job_start(x)
    db.kv_set(CHAVE, None)
    _anotar("religar_apps", "a fila aliviou: religuei o que tinha desligado", mem, agora)
    return "religou"
