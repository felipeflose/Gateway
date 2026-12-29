"""Mnemosine — Titânide da Memória e Guardiã do Catálogo OpenMetadata (parceira N2: 📚 Clio).

Autonomia:
  - Vigia a saúde do OpenMetadata (8585), a cobertura de sincronização das apps (`catalog_synced`) e as FKs do PostgreSQL.
  - Cuida de 4 SLOs: OpenMetadata Online, Cobertura do Catálogo, Apps com Erro de Sync e Integridade das FKs.
  - Autocura N1: quando OpenMetadata está online e há apps dessincronizadas, re-sincroniza automaticamente via `catalog.sync_app()`.
  - Só delega para 📚 Clio (N2) se o OpenMetadata estiver fora do ar ou se o sync continuar falhando após tentativa.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
import time
from collections.abc import Callable

from . import atlas, catalog, db, panteao, registry

log = logging.getLogger("gateway.mnemosine")

AGENTE = "mnemosine"
INTERVALO_PADRAO = int(os.environ.get("MNEMOSINE_INTERVALO", "900"))  # 15 min

_lock = threading.Lock()
_worker: threading.Thread | None = None
_om_cache: dict = {"ts": 0.0, "val": None}


def _parado_pelo_talos() -> bool:
    """O Talos desligou o OpenMetadata temporariamente para caber um modelo pesado na RAM?"""
    try:
        estado = db.kv_get("talos_apps_desligados") or {}
        return "com.flose.openmetadata" in (estado.get("labels") or ())
    except Exception:  # noqa: BLE001
        return False


def desligado_de_proposito() -> bool:
    """O Felipe ou o Talos desligou o OpenMetadata para poupar memória? Quem diz é o Talos (kv) e o launchd."""
    if _parado_pelo_talos():
        return True
    try:
        r = subprocess.run(["launchctl", "print-disabled", f"gui/{os.getuid()}"], capture_output=True, text=True, timeout=5)
        return '"com.flose.openmetadata" => disabled' in r.stdout
    except Exception:  # noqa: BLE001
        return False


def coletar_saude(*, om_override: tuple[bool, str] | None = None, max_age_s: float = 60.0) -> dict:
    """Coleta saúde do OpenMetadata, cobertura REAL no catálogo (apps, bancos, tabelas e Ω Ômega) e FKs."""
    if om_override is not None:
        om_ok, om_ver = om_override
    elif _om_cache["val"] is not None and (time.time() - _om_cache["ts"]) < max_age_s:
        om_ok, om_ver = _om_cache["val"]
    else:
        try:
            om_ok, om_ver = catalog.om().healthy()
        except Exception as e:
            om_ok, om_ver = False, str(e)[:120]
        _om_cache.update(ts=time.time(), val=(bool(om_ok), str(om_ver or "")))

    apps = registry.all_apps()
    ativas = [a for a in apps if a.get("status") != "removida" and a.get("name") != "esteira-demo"]
    sincronizadas = [a["name"] for a in ativas if a.get("catalog_synced")]
    pendentes = [{"name": a["name"], "error": a.get("catalog_error") or "pendente"} for a in ativas if not a.get("catalog_synced")]

    fks_declaradas = len(db.FKS)
    fks_ok = fks_declaradas
    if db.usando_postgres():
        try:
            row = db.one("SELECT COUNT(*) AS n FROM pg_constraint WHERE contype = 'f' AND conname LIKE 'fk_%'")
            fks_ok = int((row or {}).get("n") or 0)
        except Exception:
            pass

    aud_real: dict = {}
    if om_ok and om_override is None:
        try:
            aud_real = catalog.auditar_cobertura_real(max_age_s=max_age_s)
        except Exception as e:
            log.warning("Mnemosine erro ao auditar OpenMetadata real: %s", e)

    return {
        "om_online": bool(om_ok),
        "om_version": str(om_ver or ""),
        "om_desligado": not om_ok and desligado_de_proposito(),
        "apps_total": len(ativas),
        "apps_sincronizadas": len(sincronizadas),
        "apps_pendentes": pendentes,
        "fks_ok": fks_ok,
        "fks_declaradas": fks_declaradas,
        "auditoria_real": aud_real,
        "cobertura_total_pct": aud_real.get("cobertura_total_pct", round(len(sincronizadas) / len(ativas) * 100, 1) if ativas else 100.0),
        "cobertura_tabelas_pct": aud_real.get("cobertura_tabelas_pct", 0.0 if not om_ok else 100.0),
        "tabelas_pg_total": int(aud_real.get("tabelas_pg_total") or 0),
        "tabelas_no_om": int(aud_real.get("tabelas_no_om") or 0),
        "bancos_pg_total": int(aud_real.get("bancos_pg_total") or 0),
        "bancos_completos_om": int(aud_real.get("bancos_completos_om") or 0),
        "glossario_omega_ok": bool(aud_real.get("glossario_omega_ok", False)),
        "tudo_no_catalogo": bool(aud_real.get("tudo_no_catalogo", False)) if aud_real else (bool(om_ok) and not pendentes),
        "quando": time.time(),
    }


def slos_agente(saude: dict | None = None) -> dict:
    """5 métricas (SLOs) sob responsabilidade de Mnemosine (Catálogo Integral & Metadados)."""
    s = saude or coletar_saude()
    om_ok = bool(s.get("om_online"))
    om_desl = bool(s.get("om_desligado"))
    tot = int(s.get("apps_total") or 0)
    sinc = int(s.get("apps_sincronizadas") or 0)
    cob_apps = round(sinc / tot * 100, 1) if tot else 100.0
    aud = s.get("auditoria_real") or {}
    cob = float(aud.get("cobertura_total_pct")) if aud else cob_apps
    pend = list(s.get("apps_pendentes") or [])
    fks_decl = int(s.get("fks_declaradas") or 1)
    fks_pct = round(min(fks_decl, int(s.get("fks_ok") or 0)) / fks_decl * 100, 1)
    tabs_pg = int(s.get("tabelas_pg_total") or 0)
    tabs_om = int(s.get("tabelas_no_om") or 0)
    cob_tabs = float(s.get("cobertura_tabelas_pct") or 0.0) if om_ok else (100.0 if om_desl else 0.0)
    slos = [
        panteao.slo("om_online", "OpenMetadata Online", 100 if om_ok else 0, "%", "= 100%",
                    om_ok, critica=(not om_ok and not om_desl), detalhe=f"versão={s.get('om_version') or '-'}"),
        panteao.slo("cobertura_catalogo", "Cobertura Integral Catálogo", cob, "%", "= 100%",
                    (om_ok and cob >= 100.0 and bool(s.get("tudo_no_catalogo"))) or (om_desl and not pend),
                    critica=(om_ok and cob < 70.0),
                    detalhe=("OM desligado de propósito (RAM)" if om_desl else f"apps {sinc}/{tot} · real {cob}%")),
        panteao.slo("cobertura_tabelas_om", "Tabelas PG no OpenMetadata", cob_tabs, "%", "= 100%",
                    (om_ok and (tabs_pg == 0 or tabs_om >= tabs_pg)) or om_desl,
                    critica=(om_ok and tabs_pg > 0 and cob_tabs < 80.0),
                    detalhe=("OM desligado de propósito (RAM)" if om_desl else f"{tabs_om}/{tabs_pg} tabelas ({s.get('bancos_completos_om', 0)}/{s.get('bancos_pg_total', 0)} bancos)")),
        panteao.slo("apps_erro_sync", "Pendentes de Sync", len(pend), "", "= 0",
                    len(pend) == 0, critica=(len(pend) >= 3),
                    detalhe=", ".join(x["name"] for x in pend[:4]) or "todas ok"),
        panteao.slo("integridade_fks", "Integridade FKs PG", fks_pct, "%", "= 100%",
                    fks_pct >= 100.0, critica=(fks_pct < 90.0),
                    detalhe=f"{s.get('fks_ok', 0)}/{fks_decl} FKs"),
    ]
    return panteao.avaliar_slos(slos)


def rodar_ciclo(
    *,
    om_override: tuple[bool, str] | None = None,
    sync_fn: Callable[[dict], tuple[bool, str]] | None = None,
) -> dict:
    """Patrulha OpenMetadata: resync de apps, bancos/tabelas PG, pipelines gateway e glossário Ω Ômega."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "mnemosine já está em ronda"}
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "varrendo", "catalogo", "Inspecionando OpenMetadata, bancos, tabelas e glossário Ω...")
        saude = coletar_saude(om_override=om_override)
        acoes: list[dict] = []

        if saude["om_desligado"]:
            pass                 # desligado de propósito: não é falha, não abre delegação
        elif not saude["om_online"]:
            d = atlas.criar_delegacao(
                alvo="mnemosine:openmetadata",
                titulo="OpenMetadata fora do ar (catálogo inacessível)",
                acao_pedida=f"Verificar serviço com.flose.openmetadata (8585) e OpenSearch (9200). Detalhe: {saude['om_version']}",
                contexto=json.dumps(saude, ensure_ascii=False)[:1400],
                prioridade="alta",
                arquivos_sugeridos="gateway/catalog.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="openmetadata_offline", alvo="openmetadata", severidade="alta",
                    detalhe=saude["om_version"] or "sem resposta",
                    acao_tomada=f"Delegado para 📚 Clio ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))
        else:
            if saude["apps_pendentes"]:
                sync = sync_fn or catalog.sync_app
                for p in saude["apps_pendentes"][:5]:
                    a = registry.get(p["name"])
                    if not a:
                        continue
                    ok_s, err_s = sync(a)
                    if ok_s:
                        acoes.append(panteao.registrar_acao(
                            agente=AGENTE, tipo="resync_catalogo", alvo=p["name"], severidade="media",
                            detalhe=f"App '{p['name']}' estava fora de sincronia ({p['error']})",
                            acao_tomada=f"Autocura N1: re-sincronizou '{p['name']}' no OpenMetadata",
                            app=p["name"], status="autocura",
                        ))
                    else:
                        d = atlas.criar_delegacao(
                            alvo=f"mnemosine:sync:{p['name']}",
                            titulo=f"Falha ao sincronizar '{p['name']}' no OpenMetadata",
                            acao_pedida=f"Mnemosine tentou re-sincronizar em N1 mas falhou: {err_s}. Verificar manifesto/entidades.",
                            contexto=json.dumps(p, ensure_ascii=False),
                            prioridade="media", app=p["name"],
                            arquivos_sugeridos="gateway/catalog.py", origem=AGENTE,
                        )
                        if not d.get("duplicada"):
                            acoes.append(panteao.registrar_acao(
                                agente=AGENTE, tipo="sync_falhou", alvo=p["name"], severidade="media",
                                detalhe=str(err_s)[:300], acao_tomada=f"Delegado para 📚 Clio ({d['delegacao_id']})",
                                app=p["name"], delegacao_id=d["delegacao_id"], status="delegado",
                            ))

            # Autocura N1 integral: bancos PostgreSQL faltantes, pipelines `gw_gateway` e glossário `Omega_Gateway`
            if om_override is None and sync_fn is None and not saude.get("tudo_no_catalogo"):
                try:
                    full = catalog.sincronizar_tudo_ecossistema(incluir_omega=True)
                    aud_pos = full.get("auditoria") or {}
                    b_syn = (full.get("bancos_sync") or {}).get("tabelas_sincronizadas", 0)
                    g_syn = (full.get("glossario_sync") or {}).get("termos_sincronizados", 0)
                    if full.get("ok"):
                        acoes.append(panteao.registrar_acao(
                            agente=AGENTE, tipo="sincronizacao_integral", alvo="openmetadata", severidade="media",
                            detalhe=f"Sincronizou {b_syn} tabela(s) e {g_syn} termo(s) Ω; cobertura {aud_pos.get('cobertura_total_pct')}%",
                            acao_tomada=f"Autocura N1: catálogo integral 100% no OpenMetadata ({aud_pos.get('tabelas_no_om')}/{aud_pos.get('tabelas_pg_total')} tabelas)",
                            status="autocura",
                        ))
                    else:
                        falt = ", ".join((aud_pos.get("tabelas_faltantes") or aud_pos.get("apps_faltantes") or [])[:5])
                        d = atlas.criar_delegacao(
                            alvo="mnemosine:cobertura_incompleta",
                            titulo=f"Lacunas persistentes no catálogo OpenMetadata ({aud_pos.get('cobertura_total_pct', 0)}%)",
                            acao_pedida=f"Mnemosine sincronizou em N1 mas ainda faltam itens no OpenMetadata: {falt or full.get('gw_err') or 'ver glossário/tabelas'}.",
                            contexto=json.dumps({"bancos": aud_pos.get("bancos"), "faltantes": aud_pos.get("tabelas_faltantes", [])[:15]}, ensure_ascii=False)[:1400],
                            prioridade="media",
                            arquivos_sugeridos="gateway/catalog.py, gateway/mnemosine.py",
                            origem=AGENTE,
                        )
                        if not d.get("duplicada"):
                            acoes.append(panteao.registrar_acao(
                                agente=AGENTE, tipo="cobertura_incompleta", alvo="openmetadata", severidade="media",
                                detalhe=falt[:300] or "lacunas de catálogo",
                                acao_tomada=f"Delegado para 📚 Clio ({d['delegacao_id']})",
                                delegacao_id=d["delegacao_id"], status="delegado",
                            ))
                except Exception as e:
                    log.warning("Mnemosine erro na sincronização integral: %s", e)

        saude_pos = coletar_saude(om_override=om_override)
        # Fecha delegações de sync de apps que já estão com catalog_synced=1
        pendentes_nomes = {p["name"] for p in (saude_pos.get("apps_pendentes") or [])}
        for r_del in db.query(
            "SELECT delegacao_id, alvo FROM atlas_delegacoes WHERE alvo LIKE 'mnemosine:sync:%' AND status IN ('pendente','em_andamento')"
        ):
            app_nome = str(r_del["alvo"]).removeprefix("mnemosine:sync:")
            if app_nome and app_nome not in pendentes_nomes:
                atlas.atualizar_delegacao(
                    r_del["delegacao_id"],
                    status="concluida",
                    resolucao=f"Autocura Mnemosine: app '{app_nome}' já sincronizada no OpenMetadata (catalog_synced=1)",
                )
        if saude_pos["om_online"]:
            for r_del in db.query(
                "SELECT delegacao_id FROM atlas_delegacoes WHERE alvo='mnemosine:openmetadata' AND status IN ('pendente','em_andamento')"
            ):
                atlas.atualizar_delegacao(
                    r_del["delegacao_id"],
                    status="concluida",
                    resolucao=f"Autocura Mnemosine: OpenMetadata voltou online ({saude_pos.get('om_version') or 'ok'})",
                )
            if saude_pos.get("tudo_no_catalogo"):
                for r_del in db.query(
                    "SELECT delegacao_id FROM atlas_delegacoes WHERE alvo='mnemosine:cobertura_incompleta' AND status IN ('pendente','em_andamento')"
                ):
                    atlas.atualizar_delegacao(
                        r_del["delegacao_id"],
                        status="concluida",
                        resolucao=f"Autocura Mnemosine: cobertura 100% ({saude_pos.get('tabelas_no_om')}/{saude_pos.get('tabelas_pg_total')} tabelas)",
                    )
        av = slos_agente(saude_pos)
        fim = time.time()
        resumo = (
            f"OM {'online' if saude_pos['om_online'] else 'offline'} · "
            f"tabs {saude_pos['tabelas_no_om']}/{saude_pos['tabelas_pg_total']} · "
            f"cob {saude_pos['cobertura_total_pct']}% · metas {av['nota_slos_pct']}%"
        )
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {"ok": True, "saude": saude_pos, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"], "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    panteao.marcar_passo(AGENTE, "fila_ia", "catalogo", "Consultando LLM local (P3) sobre o catálogo de metadados...")
    saude = coletar_saude()
    prompt = (
        "Você é Mnemosine, Titânide da Memória e guardiã do catálogo OpenMetadata no Gateway. Sua parceira N2 é Clio.\n"
        "Analise o estado do catálogo abaixo e responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"CATÁLOGO:\n{json.dumps(saude, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "saúde do catálogo")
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
            alvo="mnemosine:catalogo", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="media", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="catalogo", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Diagnóstico do catálogo gerado via LLM",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Diagnóstico de catálogo concluído")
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
        time.sleep(65)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Mnemosine erro na ronda: %s", e, exc_info=True)
            time.sleep(max(120, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="mnemosine-agente", daemon=True)
    _worker.start()
    return _worker
