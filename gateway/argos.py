"""Argos — O Guardião de Cem Olhos das Aplicações Registradas (parceira N2: 🏹 Ártemis).

Autonomia:
  - Vigia todas as aplicações registradas no Gateway (`registry.all_apps()` + `procs.app_health()`).
  - Cuida de 4 SLOs: Disponibilidade das Apps, Apps Bloqueadas, Processos Saudáveis e Quedas Recorrentes.
  - Autocura N1: tenta religar com segurança apps marcadas ativas que caíram (sem entrar em crash-loop).
  - Só delega para 🏹 Ártemis (N2) se a app continuar parada após tentativa de autocura ou estiver em queda recorrente.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable

from . import atlas, db, panteao, procs, registry, talos_apps

log = logging.getLogger("gateway.argos")

AGENTE = "argos"
INTERVALO_PADRAO = int(os.environ.get("ARGOS_INTERVALO", "180"))

_lock = threading.Lock()
_worker: threading.Thread | None = None


def coletar_saude(*, apps_override: list[dict] | None = None) -> dict:
    """Inspeciona o pulso real de todas as aplicações registradas no Gateway."""
    itens: list[dict] = []
    if apps_override is not None:
        itens = list(apps_override)
    else:
        for a in registry.all_apps():
            h = procs.app_health(a)
            itens.append({
                "name": a["name"],
                "status": a["status"],
                "running": h.get("running"),
                "processes": h.get("items") or [],
                "intent_stop": bool(db.kv_get(f"intent_stop:{a['name']}")),
            })

    pelo_talos = []
    for n, a in enumerate(itens):
        processos = [dict(p) for p in a.get("processes") or []]
        caidos = [p for p in processos if not p.get("running") and talos_apps.desligado(p.get("label"))]
        if caidos:
            for p in caidos:
                p["running"] = True
                pelo_talos.append(p["label"])
            itens[n] = {**a, "processes": processos, "running": any(p.get("running") for p in processos)}

    # Apps paradas intencionalmente (intent_stop:<app>) ou fora do status 'active' não devem puxar SLOs para baixo
    com_proc = [
        a for a in itens
        if a.get("running") is not None
        and not (a.get("intent_stop") and a.get("running") is False)
        and not (a.get("running") is False and a.get("status") not in (None, "active"))
    ]
    online = [a["name"] for a in com_proc if a.get("running") is True]
    paradas = [a["name"] for a in com_proc if a.get("running") is False and a.get("status") == "active"]
    bloqueadas = [a["name"] for a in itens if a.get("status") == "blocked"]
    procs_tot = sum(len(a.get("processes") or []) for a in com_proc)
    procs_ok = sum(sum(1 for p in (a.get("processes") or []) if p.get("running")) for a in com_proc)
    return {
        "apps_total": len(itens),
        "apps_monitoradas": len(com_proc),
        "apps_online": len(online),
        "apps_paradas": paradas,
        "apps_bloqueadas": bloqueadas,
        "procs_ok": procs_ok,
        "procs_total": procs_tot,
        "pelo_talos": pelo_talos,
        "quando": time.time(),
    }


def slos_agente(saude: dict | None = None) -> dict:
    """4 métricas (SLOs) sob responsabilidade de Argos (disponibilidade das apps)."""
    s = coletar_saude() if saude is None else saude
    mon = max(0, int(s.get("apps_monitoradas") or 0))
    on = max(0, min(mon, int(s.get("apps_online") or 0)))
    if mon == 0 or on == mon:
        disp = 100.0
    else:
        disp = min(99.9, round(on / mon * 100, 1))
    paradas = list(s.get("apps_paradas") or [])
    bloq = list(s.get("apps_bloqueadas") or [])
    ptot = max(0, int(s.get("procs_total") or 0))
    pok = max(0, min(ptot, int(s.get("procs_ok") or 0)))
    procs_pct = round(pok / ptot * 100, 1) if ptot else 100.0
    disp_ok = (disp == 100.0) and (len(paradas) == 0)
    slos = [
        panteao.slo("apps_disponiveis", "Disponibilidade Apps", disp, "%", "= 100%",
                    disp_ok, critica=(mon > 0 and disp < 50.0),
                    detalhe=f"{on}/{mon} online" + (f" · paradas: {', '.join(paradas)}" if paradas else "")),
        panteao.slo("apps_paradas", "Apps Ativas Paradas", len(paradas), "", "= 0",
                    len(paradas) == 0, critica=(len(paradas) >= 2),
                    detalhe=", ".join(paradas) or "todas saudáveis"),
        panteao.slo("procs_saudaveis", "Processos Saudáveis", procs_pct, "%", ">= 90%",
                    procs_pct >= 90.0, critica=(ptot > 0 and procs_pct < 60.0),
                    detalhe=f"{pok}/{ptot} processos"),
        panteao.slo("apps_bloqueadas", "Apps Bloqueadas", len(bloq), "", "= 0",
                    len(bloq) == 0, critica=False, detalhe=", ".join(bloq) or "nenhuma"),
    ]
    return panteao.avaliar_slos(slos)


def _tentar_religar_app(nome: str) -> tuple[bool, str]:
    from . import zeus_porta
    if not zeus_porta.pode("argos", f"religar app: {nome}"):
        return (False, "o Zeus não autorizou")
    try:
        a = registry.get(nome)
        if not a:
            return False, "app não encontrada"
        if hasattr(procs, "start_app"):
            res = procs.start_app(a)
            return bool((res or {}).get("ok", True)), "start_app acionado"
        if hasattr(procs, "app_start"):
            res = procs.app_start(nome)
            return bool((res or {}).get("ok", False)), "app_start acionado"
        return False, "start_app indisponível"
    except Exception as e:
        return False, str(e)[:120]


def rodar_ciclo(
    *,
    apps_override: list[dict] | None = None,
    religar_fn: Callable[[str], tuple[bool, str]] | None = None,
    permitir_restart: bool = False,
) -> dict:
    """Patrulha as apps: detecta paradas, tenta autocura segura (quando habilitada) e delega quedas persistentes a 🏹 Ártemis."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "argos já está em ronda"}
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "varrendo", "apps", "Inspecionando pulso de todas as apps registradas...")
        saude = coletar_saude(apps_override=apps_override)
        acoes: list[dict] = []
        auto_restart = permitir_restart or (os.environ.get("ARGOS_AUTORESTART", "0") == "1")
        religar = religar_fn or _tentar_religar_app

        for app_nome in saude["apps_paradas"]:
            if auto_restart:
                ok_r, msg_r = religar(app_nome)
                if ok_r:
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="religar_app", alvo=app_nome, severidade="alta",
                        detalhe=f"App ativa '{app_nome}' estava parada",
                        acao_tomada=f"Autocura N1: religou '{app_nome}' ({msg_r})",
                        app=app_nome, status="autocura",
                    ))
                    continue
                motivo = f"Tentou religar '{app_nome}' em N1 mas falhou ({msg_r})"
            else:
                motivo = f"App ativa '{app_nome}' está parada (auto-restart conservador desligado para evitar conflito com manutenção)"

            d = atlas.criar_delegacao(
                alvo=f"argos:{app_nome}",
                titulo=f"[Argos] App '{app_nome}' está parada",
                acao_pedida=f"{motivo}. Verificar logs da app, corrigir falha de boot e confirmar /health 200.",
                contexto=json.dumps(saude, ensure_ascii=False)[:1400],
                prioridade="alta",
                app=app_nome,
                arquivos_sugeridos="gateway/procs.py, gateway/argos.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="app_parada", alvo=app_nome, severidade="alta",
                    detalhe=motivo, acao_tomada=f"Delegado para 🏹 Ártemis ({d['delegacao_id']})",
                    app=app_nome, delegacao_id=d["delegacao_id"], status="delegado",
                ))

        paradas_set = set(saude["apps_paradas"])
        for r_del in db.query(
            "SELECT delegacao_id, alvo FROM atlas_delegacoes WHERE origem='argos' AND alvo LIKE 'argos:%' AND status IN ('pendente','em_andamento')"
        ):
            app_del = str(r_del["alvo"])[6:]
            if app_del and app_del != "apps" and app_del not in paradas_set:
                atlas.atualizar_delegacao(
                    r_del["delegacao_id"],
                    status="concluida",
                    resolucao=f"Autocura Argos: app '{app_del}' voltou online ou em parada intencional",
                )

        av = slos_agente(saude)
        fim = time.time()
        resumo = f"{saude['apps_online']}/{saude['apps_monitoradas']} apps online · {len(saude['apps_paradas'])} paradas · metas {av['nota_slos_pct']}%"
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {"ok": True, "saude": saude, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"], "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    panteao.marcar_passo(AGENTE, "fila_ia", "apps", "Consultando LLM local (P3) sobre saúde das apps...")
    saude = coletar_saude()
    prompt = (
        "Você é Argos, guardião de cem olhos das apps registradas no Gateway. Sua parceira N2 é Ártemis.\n"
        "Analise o estado das apps abaixo e responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"ESTADO APPS:\n{json.dumps(saude, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "saúde das apps")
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
            alvo="argos:apps", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="media", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="apps", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Diagnóstico das apps gerado via LLM",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Diagnóstico de apps concluído")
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
        time.sleep(55)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Argos erro na ronda: %s", e, exc_info=True)
            time.sleep(max(60, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="argos-agente", daemon=True)
    _worker.start()
    return _worker
