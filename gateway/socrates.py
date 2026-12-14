"""Sócrates — O Moscardo de Atenas: Questionador Incansável de Todas as Métricas (parceiro N2: 📖 Platão).

Cadeia Socrática (melhoria contínua sem parar):
  🗣️ Sócrates (LLM pequena treinada só para julgar KPI: BOM | ATENCAO | RUIM)
     └─► questiona 👑 Olimpo (Agente Master)
            └─► cobra cada Guardião N1 / Semideus dono da métrica (executa autocura)
                   └─► se não resolveu em N1, o próprio N1 cobra seu Parceiro N2!
                          └─► se a cadeia travar/reincidir, Sócrates cobra 📖 Platão (N2).

Por que existe:
  Métricas que ficam vermelhas sem cobrança viram paisagem. Sócrates nunca para: a cada ciclo ele
  audita TODOS os KPIs do ecossistema, usa uma LLM pequena (`juiz_kpi` + `docs/playbooks/socrates.md`)
  para julgar o que está ruim e dispara a cobrança em cascata até o sistema se ajustar.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from collections.abc import Callable
from typing import Any

from . import ai_queue, atlas, db, panteao

log = logging.getLogger("gateway.socrates")

AGENTE = "socrates"
PRIORIDADE_FILA = 5  # P5 = menor prioridade da Fila de IA: NUNCA fura fila de ninguém!
MAX_MODELO_SOCRATES_GB = 3.0  # Só passa na fila com micro-modelo (0.5B–3B) para não atrapalhar o fluxo
INTERVALO_PADRAO = int(os.environ.get("SOCRATES_INTERVALO", "60"))  # 60s enquanto houver qualquer KPI fora da meta!
INTERVALO_VERDE = int(os.environ.get("SOCRATES_INTERVALO_VERDE", "180"))  # só desacelera quando 100% verde
# 0 = ILIMITADO: cobra TODOS os KPIs fora da meta em todo ciclo até zerar as dúvidas!
MAX_COBRANCAS_POR_CICLO = int(os.environ.get("SOCRATES_MAX_COBRANCAS", "0"))

_lock = threading.Lock()
_worker: threading.Thread | None = None


def coletar_todos_kpis(pan: dict[str, Any] | None = None) -> dict[str, Any]:
    """Lê TODAS as métricas (SLOs) dos Guardiões, Semideuses, Arquitetura e Fila N2 numa lista unificada."""
    snap = pan if pan is not None else panteao.estado_completo_panteao()
    kpis: list[dict[str, Any]] = []

    for a in snap.get("agentes") or []:
        aid = a.get("id")
        if aid == AGENTE:
            continue
        for s in a.get("slos") or []:
            ok = bool(s.get("ok"))
            sev = str(s.get("severidade") or ("ok" if ok else "atencao"))
            veredito = "BOM" if ok else ("RUIM" if sev == "critica" else "ATENCAO")
            kpis.append({
                "kpi_id": f"{aid}:{s.get('id')}",
                "kpi_nome": f"{a.get('icone', '')} {a.get('nome', aid)} · {s.get('nome', '')}".strip(),
                "alvo_agente": aid,
                "app": None,
                "valor": f"{s.get('valor')}{s.get('unidade', '')}",
                "meta": str(s.get("meta") or ""),
                "detalhe": str(s.get("detalhe") or ""),
                "ok": ok,
                "severidade": sev,
                "veredito_obj": veredito,
            })

    for sm in snap.get("semideuses") or []:
        app = sm.get("app")
        if app == "esteira-demo":
            continue
        for s in sm.get("slos") or []:
            ok = bool(s.get("ok"))
            sev = str(s.get("severidade") or ("ok" if ok else "atencao"))
            veredito = "BOM" if ok else ("RUIM" if sev == "critica" else "ATENCAO")
            kpis.append({
                "kpi_id": f"semideus:{app}:{s.get('id')}",
                "kpi_nome": f"{sm.get('icone', '⚔️')} {sm.get('nome', app)} ({app}) · {s.get('nome', '')}",
                "alvo_agente": "semideus",
                "app": app,
                "valor": f"{s.get('valor')}{s.get('unidade', '')}",
                "meta": str(s.get("meta") or ""),
                "detalhe": str(s.get("detalhe") or ""),
                "ok": ok,
                "severidade": sev,
                "veredito_obj": veredito,
            })

    # Também fiscaliza a própria fila de delegações N2 (ninguém escapa do Sócrates!)
    rg = snap.get("resumo_global") or {}
    pend_n2 = int(rg.get("delegacoes_pendentes") or 0)
    kpis.append({
        "kpi_id": "conselho_n2:pendencias",
        "kpi_nome": "⚖️ Conselho N2 · Delegações Pendentes",
        "alvo_agente": "conselho_n2",
        "app": None,
        "valor": str(pend_n2),
        "meta": "<= 10",
        "detalhe": f"{pend_n2} aguardando atendimento N2 (launchd 08:00 ou Chamar N2)",
        "ok": pend_n2 <= 10,
        "severidade": "ok" if pend_n2 <= 10 else ("critica" if pend_n2 > 25 else "atencao"),
        "veredito_obj": "BOM" if pend_n2 <= 10 else ("RUIM" if pend_n2 > 25 else "ATENCAO"),
    })

    tot = len(kpis)
    bons = sum(1 for k in kpis if k["veredito_obj"] == "BOM")
    atencao = sum(1 for k in kpis if k["veredito_obj"] == "ATENCAO")
    ruins = sum(1 for k in kpis if k["veredito_obj"] == "RUIM")
    return {
        "timestamp": time.time(),
        "total_kpis": tot,
        "bons": bons,
        "atencao": atencao,
        "ruins": ruins,
        "nota_kpis_pct": round(bons / max(1, tot) * 100.0, 1),
        "kpis": kpis,
    }


def julgar_kpi(
    kpi: dict[str, Any],
    *,
    usar_llm: bool = True,
    pedir: Callable[..., dict] | None = None,
) -> dict[str, Any]:
    """Julga se o KPI está BOM | ATENCAO | RUIM usando a LLM pequena (`juiz_kpi`) ou fallback determinístico instantâneo."""
    veredito = str(kpi.get("veredito_obj") or ("BOM" if kpi.get("ok") else "RUIM"))
    pergunta_padrao = (
        f"👑 Olimpo, por que '{kpi['kpi_nome']}' está em {kpi['valor']} (meta {kpi['meta']})? "
        f"Cobre {kpi['alvo_agente']} agora para ajustar em N1 — e se falhar, que o N1 cobre o N2!"
    )
    modelo = None

    pode_llm = usar_llm
    if pode_llm and pedir is None:
        # Sócrates SEMPRE passa pela Fila de IA em P5 (sem furar ninguém), mas só usando micro-modelo (<= 3 GB)
        # para não derrubar o fluxo; se só houver 14B instalado, provoca o Prometeu por 0.5B/1.5B primeiro!
        try:
            from . import arsenal, prometeu
            ficha = prometeu.arma_para_agente(AGENTE)
            ram_arma = float((ficha.get("arma") or arsenal.descrever_arma(ficha.get("modelo") or "")).get("ram_tipica_gb") or 9.0)
            if ram_arma > MAX_MODELO_SOCRATES_GB:
                pode_llm = False
                prometeu.provocar_arma(AGENTE, f"precisa de micro-modelo (<= {MAX_MODELO_SOCRATES_GB} GB, ex.: qwen2.5:0.5b), atual pesa {ram_arma} GB", modelo_atual=ficha.get("modelo"))
        except Exception:
            pode_llm = False

    if pode_llm:
        prompt = (
            f"KPI: {kpi['kpi_nome']}\n"
            f"Valor atual: {kpi['valor']}\n"
            f"Meta: {kpi['meta']}\n"
            f"Agente responsável: {kpi['alvo_agente']}\n"
            f"Detalhe: {kpi.get('detalhe', '')}\n"
            'Julgue com rigor socrático e responda SOMENTE JSON: {"veredito": "BOM|ATENCAO|RUIM", "pergunta": "..."}'
        )
        fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t, prioridade=PRIORIDADE_FILA, timeout=45))
        try:
            resp = fn(prompt, f"julgar KPI {kpi['kpi_id']}")
            if resp.get("ok"):
                modelo = resp.get("model")
                d = atlas._extrair_json(str(resp.get("response") or ""))
                if isinstance(d, dict):
                    v_llm = str(d.get("veredito") or "").strip().upper().replace("Ç", "C").replace("Ã", "A")
                    if v_llm in ("BOM", "ATENCAO", "RUIM"):
                        # Segurança: nunca deixar a LLM pequena declarar BOM um KPI objetivamente crítico!
                        if not (kpi.get("veredito_obj") == "RUIM" and v_llm == "BOM"):
                            veredito = v_llm
                    p_llm = str(d.get("pergunta") or "").strip()
                    if len(p_llm) >= 12:
                        pergunta_padrao = p_llm[:240]
            elif pedir is None:
                err_txt = str(resp.get("error") or "erro")
                if "cancel" in err_txt.lower() or "cérbero" in err_txt.lower():
                    panteao.marcar_passo(AGENTE, "derrubado_cerbero", kpi["kpi_id"], "Derrubado pelo 🐺 Cérbero na fila P5 — voltando no próximo ciclo!")
                else:
                    try:
                        from . import prometeu
                        prometeu.provocar_arma(AGENTE, f"juiz_kpi falhou: {err_txt}", modelo_atual=resp.get("model"))
                    except Exception:
                        pass
        except Exception as e:
            log.debug("Sócrates fallback determinístico no KPI %s: %s", kpi["kpi_id"], e)

    return {
        "veredito": veredito,
        "pergunta": pergunta_padrao[:260],
        "modelo": modelo,
    }


def _registrar_interrogatorio(
    *,
    ciclo: int,
    kpi: dict[str, Any],
    julgamento: dict[str, Any],
    resp_olimpo: dict[str, Any],
) -> dict[str, Any]:
    agora = time.time()
    iid = hashlib.sha256(f"{ciclo}|{kpi['kpi_id']}|{int(agora)}".encode("utf-8")).hexdigest()[:16]
    app_fk = panteao._app_valida_fk(kpi.get("app"))
    mod = julgamento.get("modelo")
    if mod:
        db.garantir_modelo(mod)
    db.execute(
        "INSERT OR REPLACE INTO socrates_interrogatorios("
        "interrogatorio_id, ciclo, kpi_id, kpi_nome, alvo_agente, app, valor_atual, meta, veredito, "
        "pergunta_socrates, resposta_olimpo, acao_n1, cobranca_n2, delegacao_id, status, modelo, criado_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            iid, ciclo, kpi["kpi_id"][:100], kpi["kpi_nome"][:140], kpi["alvo_agente"][:40], app_fk,
            str(kpi.get("valor") or "")[:60], str(kpi.get("meta") or "")[:60], julgamento["veredito"],
            julgamento["pergunta"][:260],
            str(resp_olimpo.get("resposta_olimpo") or "")[:360],
            str(resp_olimpo.get("acao_n1") or "")[:360],
            str(resp_olimpo.get("cobranca_n2") or "")[:360],
            resp_olimpo.get("delegacao_id"),
            str(resp_olimpo.get("status") or "em_ajuste")[:30],
            mod, agora,
        ),
    )
    return {
        "interrogatorio_id": iid,
        "ciclo": ciclo,
        "kpi_id": kpi["kpi_id"],
        "kpi_nome": kpi["kpi_nome"],
        "alvo_agente": kpi["alvo_agente"],
        "veredito": julgamento["veredito"],
        "pergunta_socrates": julgamento["pergunta"],
        "resposta_olimpo": resp_olimpo.get("resposta_olimpo"),
        "acao_n1": resp_olimpo.get("acao_n1"),
        "cobranca_n2": resp_olimpo.get("cobranca_n2"),
        "delegacao_id": resp_olimpo.get("delegacao_id"),
        "status": resp_olimpo.get("status"),
        "modelo": mod,
        "criado_em": agora,
    }


def listar_interrogatorios(limit: int = 30) -> list[dict[str, Any]]:
    return db.query("SELECT * FROM socrates_interrogatorios ORDER BY criado_em DESC LIMIT ?", (limit,))


def rodar_ciclo(
    *,
    kpis_override: dict[str, Any] | None = None,
    usar_llm: bool = True,
    pedir: Callable[..., dict] | None = None,
    executar_olimpo: Callable[[dict[str, Any], str], dict[str, Any]] | None = None,
    max_cobrancas: int = MAX_COBRANCAS_POR_CICLO,
) -> dict[str, Any]:
    """Ciclo incansável de Sócrates: julga TODOS os KPIs e dispara a cadeia Sócrates → Olimpo → N1 → N2."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "sócrates já está interrogando o Olimpo"}
    inicio = time.time()
    try:
        ciclo = int(db.kv_get("socrates_ciclos") or 0) + 1
        db.kv_set("socrates_ciclos", ciclo)
        db.kv_set("socrates_heartbeat", inicio)
        panteao.marcar_passo(AGENTE, "interrogando", "olimpo", f"Ciclo #{ciclo}: auditando todos os KPIs do ecossistema...")

        foto = kpis_override if kpis_override is not None else coletar_todos_kpis()
        fora = [k for k in (foto.get("kpis") or []) if not k.get("ok")]
        # Prioriza RUIM antes de ATENCAO; por padrão (max_cobrancas <= 0) SEM LIMITE — cobra TODOS os KPIs fora da meta!
        fora.sort(key=lambda k: (0 if k["veredito_obj"] == "RUIM" else 1, k["kpi_id"]))
        limite = int(max_cobrancas or 0)
        if not fora:
            alvos = []
        elif limite <= 0:
            alvos = fora
        else:
            cursor = int(db.kv_get("socrates_cursor") or 0)
            rot = fora[cursor % len(fora):] + fora[:cursor % len(fora)]
            alvos = rot[:limite]
            db.kv_set("socrates_cursor", (cursor + len(alvos)) % max(1, len(fora)))

        from . import olimpo
        responder_fn = executar_olimpo or olimpo.responder_socrates

        interrogatorios: list[dict[str, Any]] = []
        acoes: list[dict[str, Any]] = []

        for kpi in alvos:
            julg = julgar_kpi(kpi, usar_llm=usar_llm, pedir=pedir)
            if julg["veredito"] == "BOM":
                continue
            panteao.marcar_passo(AGENTE, "cobrando_olimpo", kpi["alvo_agente"], julg["pergunta"][:180], modelo=julg.get("modelo"))
            resp_ol = responder_fn(kpi, julg["pergunta"])
            reg = _registrar_interrogatorio(ciclo=ciclo, kpi=kpi, julgamento=julg, resp_olimpo=resp_ol)
            interrogatorios.append(reg)

            st_ac = "autocura" if resp_ol.get("status") == "resolvido_n1" else ("delegado" if resp_ol.get("delegacao_id") else "tratado")
            acoes.append(panteao.registrar_acao(
                agente=AGENTE,
                tipo="interrogatorio_kpi",
                alvo=kpi["kpi_id"][:100],
                severidade="alta" if julg["veredito"] == "RUIM" else "media",
                detalhe=f"[{julg['veredito']}] {kpi['kpi_nome']}={kpi['valor']} (meta {kpi['meta']})",
                acao_tomada=f"Cobrou Olimpo → {kpi['alvo_agente']}: {resp_ol.get('acao_n1') or resp_ol.get('cobranca_n2') or 'cobrado'}",
                app=kpi.get("app"),
                modelo=julg.get("modelo"),
                delegacao_id=resp_ol.get("delegacao_id"),
                status=st_ac,
                bucket_min=10,
            ))

        # Se há muitos KPIs RUINS crônicos (>= 8), Sócrates também aciona 📖 Platão (N2) com visão sistêmica
        if int(foto.get("ruins") or 0) >= 8:
            d = atlas.criar_delegacao(
                alvo="socrates:kpis_cronicos",
                titulo=f"[Sócrates] {foto['ruins']} KPIs críticos simultâneos no ecossistema ({foto['nota_kpis_pct']}% verdes)",
                acao_pedida=(
                    f"Sócrates cobrou o Olimpo e os N1s no ciclo #{ciclo}, mas ainda há {foto['ruins']} KPIs críticos "
                    f"e {foto['atencao']} em atenção. Atuar na causa raiz sistêmica (SSD, modelos leves 7B/3B, erros ativos)."
                ),
                contexto=json.dumps([k for k in (foto.get("kpis") or []) if k["veredito_obj"] == "RUIM"][:10], ensure_ascii=False)[:1400],
                prioridade="alta",
                arquivos_sugeridos="gateway/socrates.py, gateway/prometeu.py",
                origem=AGENTE,
            )
            if not d.get("duplicada"):
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="cobranca_platao", alvo="ecossistema", severidade="alta",
                    detalhe=f"{foto['ruins']} KPIs críticos no ciclo #{ciclo}",
                    acao_tomada=f"Escalado sistemicamente para 📖 Platão ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"], status="delegado",
                ))

        av = slos_agente(foto)
        fim = time.time()
        db.kv_set("socrates_heartbeat", fim)
        resumo = (
            f"Ciclo #{ciclo}: 100% OK ({foto['bons']}/{foto['total_kpis']} BOM) — Sócrates em paz!"
            if not fora
            else f"Ciclo #{ciclo}: {foto['bons']}/{foto['total_kpis']} KPIs BOM ({foto['nota_kpis_pct']}%) · {foto['ruins']} RUIM · {len(interrogatorios)} cobrança(s) P5 em cascata"
        )
        panteao.marcar_passo(AGENTE, "em_paz" if not fora else "questionando_24x7", "", resumo)
        return {
            "ok": True,
            "ciclo": ciclo,
            "saude": foto,
            "interrogatorios": interrogatorios,
            "slos": av["slos"],
            "nota_slos_pct": av["nota_slos_pct"],
            "acoes": acoes,
            "duracao_s": round(fim - inicio, 1),
        }
    finally:
        _lock.release()


def slos_agente(saude: dict[str, Any] | None = None) -> dict[str, Any]:
    """4 métricas (SLOs) sob responsabilidade de 🗣️ Sócrates."""
    s = saude or coletar_todos_kpis()
    nota = float(s.get("nota_kpis_pct") or 0.0)
    ruins = int(s.get("ruins") or 0)
    ult = listar_interrogatorios(limit=40)
    res_n1 = sum(1 for x in ult if x.get("status") == "resolvido_n1")
    taxa_n1 = round(res_n1 / len(ult) * 100.0, 1) if ult else 100.0
    hb = float(db.kv_get("socrates_heartbeat") or 0.0)
    idade_hb_min = round((time.time() - hb) / 60.0, 1) if hb else 0.0
    vivo = bool((_worker is not None and _worker.is_alive()) or (hb > 0 and idade_hb_min <= 20.0))
    slos = [
        panteao.slo("kpis_no_verde", "KPIs Globais no Verde", nota, "%", ">= 80%",
                    nota >= 80.0, critica=(nota < 50.0), detalhe=f"{s.get('bons', 0)}/{s.get('total_kpis', 0)} BOM"),
        panteao.slo("kpis_ruins", "KPIs Críticos (RUIM)", ruins, "", "= 0",
                    ruins == 0, critica=(ruins > 3), detalhe=f"{s.get('atencao', 0)} em atenção"),
        panteao.slo("taxa_ajuste_n1", "Ajustes Resolvidos em N1", taxa_n1, "%", ">= 50%",
                    taxa_n1 >= 50.0 or len(ult) < 3, critica=False, detalhe=f"{res_n1}/{len(ult)} cobranças"),
        panteao.slo("vigilia_ininterrupta", "Moscardo Incansável", 100 if vivo else 0, "%", "= 100%",
                    vivo, critica=(not vivo), detalhe=f"ciclo #{db.kv_get('socrates_ciclos') or 0}"),
    ]
    return panteao.avaliar_slos(slos)


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict[str, Any]:
    """Síntese filosófica/prática de Sócrates sobre os piores KPIs usando a fila de IA."""
    foto = coletar_todos_kpis()
    ruins = [k for k in foto["kpis"] if k["veredito_obj"] != "BOM"][:12]
    prompt = (
        "Você é 🗣️ Sócrates, o Moscardo de Atenas. Liste em JSON válido (pt-BR) os 3 piores KPIs e a cobrança exata "
        'para o Olimpo: {"diagnostico": "...", "acoes_imediatas": ["..."], "delegar_n2": false, "tarefa_n2_titulo": "", "tarefa_n2_acao": ""}\n\n'
        f"KPIs FORA DA META ({len(ruins)}):\n{json.dumps(ruins, ensure_ascii=False)[:2200]}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "síntese socrática de KPIs")
    if not resp.get("ok"):
        return {"ok": False, "error": resp.get("error")}
    dados = atlas._extrair_json(str(resp.get("response") or ""))
    if not isinstance(dados, dict):
        dados = {"diagnostico": str(resp.get("response") or "")[:400], "acoes_imediatas": []}
    diag = {
        "quando": time.time(), "modelo": resp.get("model"), "task_id": resp.get("task_id"),
        "diagnostico": str(dados.get("diagnostico") or "")[:400],
        "acoes_imediatas": [str(x)[:200] for x in (dados.get("acoes_imediatas") or [])[:5]],
    }
    db.kv_set(f"{AGENTE}_diagnostico", diag)
    return {"ok": True, **diag}


def estado_completo(pan: dict[str, Any] | None = None) -> dict[str, Any]:
    foto = coletar_todos_kpis(pan=pan)
    av = slos_agente(foto)
    return panteao.estado_agente_generico(
        AGENTE, _worker,
        extra={
            "saude": foto,
            "ciclos": int(db.kv_get("socrates_ciclos") or 0),
            "heartbeat": db.kv_get("socrates_heartbeat"),
            "interrogatorios": listar_interrogatorios(limit=80),
            "slos": av["slos"],
            "nota_slos_pct": av["nota_slos_pct"],
        },
    )


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    """Inicia o Moscardo incansável: roda 24/7 sem nunca morrer e pressiona o sistema até os KPIs ficarem verdes."""
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(20)
        while True:
            restantes = 1
            try:
                if not panteao.pausado(AGENTE):
                    res = rodar_ciclo()
                    sa = (res or {}).get("saude") or {}
                    restantes = int(sa.get("ruins") or 0) + int(sa.get("atencao") or 0)
            except Exception as e:
                log.warning("Sócrates erro na ronda (mas não para!): %s", e, exc_info=True)
            espera = max(30, int(intervalo)) if restantes > 0 else max(60, int(INTERVALO_VERDE))
            time.sleep(espera)

    _worker = threading.Thread(target=_laco, name="socrates-moscardo", daemon=True)
    _worker.start()
    return _worker
