"""O Talos desliga apps para caber um modelo pesado e religa depois (Felipe, 23/12/2026: "talos pode derrubar sem dó").

Felipe, 24/12: "o Talos deve derrubar qualquer processo, menos os processos base". Vale para serviços (launchd);
programas com janela ficam. Base: Gateway e seus agentes (com o WhatsApp), mac-acordado, PostgreSQL, Ollama e o que
não é com.flose.* nem sh.brew.* (macOS, sessões do Claude). O trabalho mora no Jira e no banco, então desligar não
perde nada; o pedido do app derrubado que esperava na fila é cancelado. Parar com isto: kv `talos_apps_pausado` = true.
"""
from __future__ import annotations

import re

from . import db, procs, talos

SENTINELAS = ("com.flose.falador-watchdog", "com.flose.falador-autoheal")   # religam os outros: caem primeiro
APPS = (("obsidian-graph", ("com.flose.obsidian-flask",)),
        ("investigador", ("com.flose.investigador", "com.flose.investigador-painel")),
        ("infra-dados", ("com.flose.openmetadata", "sh.brew.opensearch")),
        ("falador", ("com.flose.falador",)))
BASE = ("com.flose.gateway", "com.flose.panteao", "com.flose.mac-acordado", "sh.brew.postgresql", "sh.brew.ollama")
CHAVE, PAUSADO = "talos_apps_desligados", "talos_apps_pausado"
CALMA_S = 300
_PESADO = re.compile(r":(1[0-9]|[2-9][0-9])b")


def desligado(label) -> bool:
    """O Talos desligou este serviço de propósito? Para o Ω e o Argos isso não é queda (Felipe, 29/12/2026)."""
    return bool(label) and label in ((db.kv_get(CHAVE) or {}).get("labels") or ())


def _tarefas(q):
    with q._lock:
        return list(q._heap) + ([q._active] if q._active else [])


def _esperando(q):
    """As que não couberam: a fila anotou quanto o modelo precisa."""
    return [t for t in _tarefas(q) if float(t.meta.get("precisa_gb") or 0) > q.GRANDE_GB]


def _tem_pesado(q):
    """Modelo pesado esperando ou rodando: enquanto houver, nada religa."""
    return bool(_esperando(q)) or any(_PESADO.search(getattr(t, "model", "") or "") for t in _tarefas(q))


def _ligados():
    return {j["label"] for j in procs.launchd_jobs() if j["loaded"]}


def _pesado(t) -> bool:
    return float(t.meta.get("precisa_gb") or 0) > 5.0 or bool(_PESADO.search(getattr(t, "model", "") or ""))


def _donos(q) -> set[str]:
    """Só o app do pedido pesado que roda (ou do próximo) é poupado: derrubá-lo jogaria fora o que a memória paga."""
    with q._lock:
        fila, ativa = sorted(q._heap), q._active
    t = next((x for x in ([ativa] if ativa else []) + fila if _pesado(x)), None)
    return {t.app} if t else set()


def _alvos(donos) -> list[tuple[str, str]]:
    """(app, label) do que está de pé e não é base. Serviço que não está na lista só entra se tiver processo."""
    jobs = [j for j in procs.launchd_jobs() if j["loaded"]]
    ligados = {j["label"] for j in jobs}
    listados = [(app, x) for app, labels in APPS for x in labels]
    conhecidos = {x for _, x in listados} | set(SENTINELAS)
    outros = [(x.split(".", 2)[-1], x) for x in sorted(j["label"] for j in jobs if j.get("pid"))
              if x.startswith(("com.flose.", "sh.brew.")) and not x.startswith(BASE) and x not in conhecidos]
    alvos = outros + [(app, x) for app, x in listados if x in ligados]
    return ([("vigias", x) for x in SENTINELAS if x in ligados] + [(app, x) for app, x in alvos if app not in donos])


def liberar(donos=frozenset(), q=None) -> list[str]:
    """Derruba tudo que não é base, menos o app que usa o modelo. Devolve os nomes (vazio: não havia o quê)."""
    from . import zeus_porta
    if not zeus_porta.pode("talos", "derrubar app: abrir memória para o modelo"):
        return []
    if db.kv_get(PAUSADO):
        return []
    feitos = [(app, x) for app, x in _alvos(donos) if procs.job_stop(x)["ok"]]
    if not feitos:
        return []
    estado = db.kv_get(CHAVE) or {"labels": []}
    estado["labels"] += [x for _, x in feitos if x not in estado["labels"]]
    estado["vazio_desde"] = None
    db.kv_set(CHAVE, estado)
    nomes = list(dict.fromkeys(app for app, _ in feitos))
    if q is not None:
        for app in nomes:                       # quem pediu morreu junto: não gasta 10 GB para ninguém
            q.cancel_app(app)
    return nomes


def _anotar(acao, porque, mem, agora):
    talos.registrar("regra", "modelo_pesado", acao, porque, porque, mem, agora)


def ajustar(q, agora, mem):
    estado = db.kv_get(CHAVE)
    if not estado:
        esperando = _esperando(q)
        if not esperando or mem["livre_gb"] >= max(float(t.meta["precisa_gb"]) for t in esperando):
            return None
        nomes = liberar(_donos(q), q)
        if not nomes:
            return None
        _anotar("desligar_apps", f"desliguei {', '.join(nomes)} para caber um modelo pesado", mem, agora)
        return "desligou"
    pausado, calmo = bool(db.kv_get(PAUSADO)), not _tem_pesado(q)
    estado["vazio_desde"] = (estado.get("vazio_desde") or agora) if calmo else None
    db.kv_set(CHAVE, estado)
    if not pausado and (not calmo or agora - estado["vazio_desde"] < CALMA_S):
        if calmo:                                   # esperando os 5 minutos: o que já caiu continua no chão
            ligados = _ligados()
            for x in estado["labels"]:
                if x in ligados:
                    procs.job_stop(x)
            return None
        antes = set(estado["labels"])               # com pesado na fila, cai também o app novo ou religado por fora
        liberar(_donos(q), q)
        novos = [x for x in db.kv_get(CHAVE)["labels"] if x not in antes]
        if not novos:
            return None
        _anotar("desligar_apps", f"desliguei {', '.join(novos)}: há modelo pesado na fila", mem, agora)
        return "desligou"
    for x in reversed(estado["labels"]):
        procs.job_start(x)
    db.kv_set(CHAVE, None)
    _anotar("religar_apps", "a fila aliviou: religuei o que tinha desligado", mem, agora)
    return "religou"
