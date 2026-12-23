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
import re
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
REPETIR_APOS_S = int(os.environ.get("SOCRATES_REPETIR_APOS", str(4 * 3600)))  # mesma queixa, sem novidade
ANDAMENTO_APOS_S = int(os.environ.get("SOCRATES_ANDAMENTO_APOS", "1800"))  # em ajuste/esteira: a cadeia precisa subir
PROVA_APOS_S = int(os.environ.get("SOCRATES_PROVA_APOS", "900"))  # "resolvido" com o KPI ainda vermelho
INTERVALO_VERDE = int(os.environ.get("SOCRATES_INTERVALO_VERDE", "180"))  # só desacelera quando 100% verde
# 0 = ILIMITADO: cobra TODOS os KPIs fora da meta em todo ciclo até zerar as dúvidas!
MAX_COBRANCAS_POR_CICLO = int(os.environ.get("SOCRATES_MAX_COBRANCAS", "0"))

_lock = threading.Lock()
_worker: threading.Thread | None = None


def coletar_kpis_modelos_arsenal(
    *,
    instalados_override: list[str] | None = None,
    agora: float | None = None,
) -> list[dict[str, Any]]:
    """Sócrates inspeciona TODOS os modelos disponíveis (instalados, catálogo, Arena e histórico antigo) e questiona o 🔥 Prometeu."""
    from . import arena_prometeu, prometeu

    now = time.time() if agora is None else float(agora)
    kpis: list[dict[str, Any]] = []
    instalados = list(instalados_override) if instalados_override is not None else atlas._modelos_instalados_fila()
    inst_set = set(instalados)
    total_fns = len(arena_prometeu.FUNCOES)

    # Mapa de provas na Arena por modelo
    provas_rows = arena_prometeu.provas_validas()   # nunca cobra por nota de bateria antiga
    provas_por_mod: dict[str, dict[str, dict]] = {}
    for r in provas_rows:
        provas_por_mod.setdefault(str(r["model"]), {})[str(r["funcao"])] = dict(r)

    # 1. Modelos instalados que ainda NÃO viraram armas completamente testadas na Arena
    for mod in instalados:
        if "embed" in mod.lower():
            continue
        p_mod = provas_por_mod.get(mod) or {}
        faltam = [fn for fn in arena_prometeu.FUNCOES if fn not in p_mod]
        if faltam:
            n_ok = total_fns - len(faltam)
            kpis.append({
                "kpi_id": f"prometeu:modelo_sem_prova:{mod}",
                "kpi_nome": f"🔥 Prometeu · Modelo sem Arena ({mod})",
                "alvo_agente": "prometeu",
                "app": None,
                "modelo_alvo": mod,
                "tipo_modelo_kpi": "modelo_sem_prova",
                "valor": f"{n_ok}/{total_fns} funções",
                "meta": f"{total_fns}/{total_fns} funções",
                "detalhe": f"Faltam provas na Arena em: {', '.join(faltam)}",
                "pergunta_custom": (
                    f"🔥 Prometeu, por que o modelo `{mod}` está instalado mas só tem {n_ok}/{total_fns} provas na Arena "
                    f"(faltando {', '.join(faltam)})? Por que essa LLM ainda não virou uma arma medida?"
                ),
                "ok": False,
                "severidade": "atencao",
                "veredito_obj": "ATENCAO",
            })

        # 2. Armas com nota BAIXA (< 75%) na Arena em alguma função
        for fn, pr in p_mod.items():
            nota = float(pr.get("nota_pct") or 0.0)
            if nota < arena_prometeu.NOTA_MINIMA_ARMA_BOA:
                kpis.append({
                    "kpi_id": f"prometeu:arma_nota_baixa:{mod}:{fn}",
                    "kpi_nome": f"🔥 Prometeu · Nota baixa {mod} em {fn}",
                    "alvo_agente": "prometeu",
                    "app": None,
                    "modelo_alvo": mod,
                    "funcao_alvo": fn,
                    "tipo_modelo_kpi": "arma_nota_baixa",
                    "valor": f"{nota:.0f}%",
                    "meta": f">= {arena_prometeu.NOTA_MINIMA_ARMA_BOA:.0f}%",
                    "detalhe": f"latência={pr.get('latencia_s', '?')}s na Arena",
                    "pergunta_custom": (
                        f"🔥 Prometeu, por que a arma `{mod}` tirou só {nota:.0f}% na Arena em `{fn}` (meta >= 75%)? "
                        f"Falta melhorar o `.md`, ajustar contexto ou substituir por outra arma?"
                    ),
                    "ok": False,
                    "severidade": "critica" if nota < 50.0 else "atencao",
                    "veredito_obj": "RUIM" if nota < 50.0 else "ATENCAO",
                })

    # 3. Resultados antigos e regressões históricas em ai_tasks (7d vs 30d)
    desde_30d = now - 30 * 86400
    desde_7d = now - 7 * 86400
    #    Só conta o que o modelo rodou: cancelada, SSD cheio e reinício não são erro dele (mesma régua do Prometeu)
    hist_rows = db.query(
        "SELECT model, "
        "COUNT(*) AS tot30, "
        "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok30, "
        "SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END) AS tot7, "
        "SUM(CASE WHEN created_at >= ? AND status='completed' THEN 1 ELSE 0 END) AS ok7 "
        "FROM ai_tasks WHERE created_at >= ? AND COALESCE(model, '') != '' "
        f"AND (status = 'completed' OR (status IN ('failed', 'error') AND {prometeu.sql_culpa_do_modelo()})) "
        "GROUP BY model HAVING COUNT(*) >= 5",
        (desde_7d, desde_7d, desde_30d),
    )
    for r in hist_rows:
        mod = str(r["model"])
        if "whisper" in mod.lower() or "embed" in mod.lower():
            continue
        tot30, ok30 = int(r["tot30"] or 0), int(r["ok30"] or 0)
        tot7, ok7 = int(r["tot7"] or 0), int(r["ok7"] or 0)
        taxa30 = round(ok30 / max(1, tot30) * 100.0, 1)
        taxa7 = round(ok7 / max(1, tot7) * 100.0, 1) if tot7 >= 3 else taxa30
        queda = round(taxa30 - taxa7, 1)
        if taxa7 < 70.0 or taxa30 < 70.0 or queda >= 15.0:
            kpis.append({
                "kpi_id": f"prometeu:modelo_historico:{mod}",
                "kpi_nome": f"🔥 Prometeu · Histórico antigo de {mod}",
                "alvo_agente": "prometeu",
                "app": None,
                "modelo_alvo": mod,
                "tipo_modelo_kpi": "modelo_historico",
                "valor": f"{taxa7}% (7d) vs {taxa30}% (30d)",
                "meta": ">= 75% estável",
                "detalhe": f"{ok30}/{tot30} OK em 30d · {ok7}/{tot7} OK em 7d",
                "pergunta_custom": (
                    f"🔥 Prometeu, olhando os resultados antigos de `{mod}` ({taxa7}% em 7d vs {taxa30}% em 30d em {tot30} execuções), "
                    f"por que essa LLM tem taxa baixa ou perdeu rendimento? Deve ir para o 🌋 Tártaro ou trocar de função?"
                ),
                "ok": False,
                "severidade": "critica" if taxa7 < 50.0 else "atencao",
                "veredito_obj": "RUIM" if taxa7 < 50.0 else "ATENCAO",
            })

    # 4. Modelos disponíveis no catálogo/arsenal essencial que ainda NÃO foram equipados como arma
    desejados: list[tuple[str, str]] = [(m, f) for m, f, _ in prometeu.ARSENAL_ESSENCIAL]
    vistos_d = {m for m, _ in desejados}
    try:
        for r in db.query("SELECT model FROM model_cards WHERE COALESCE(aptidao, '') != 'barrado' LIMIT 20"):
            m = str(r["model"] or "").strip()
            if m and m not in vistos_d and "embed" not in m.lower() and "whisper" not in m.lower():
                desejados.append((m, "catalogo"))
                vistos_d.add(m)
    except Exception:
        pass
    # O garimpo já baixou, provou e dispensou: a pergunta "por que não virou arma?" está respondida
    dispensados = {str(r["model"]) for r in db.query("SELECT model FROM garimpo WHERE status = 'apagado'")}
    for mod, fn in desejados:
        if mod in inst_set or (fn == "catalogo" and mod in dispensados):
            continue
        pr_ant = provas_por_mod.get(mod) or {}
        if pr_ant and max(float(v.get("nota_pct") or 0) for v in pr_ant.values()) < 50.0:
            continue  # já foi testado antes e reprovado (< 50%), não precisa cobrar virar arma
        kpis.append({
            "kpi_id": f"prometeu:modelo_nao_arma:{mod}",
            "kpi_nome": f"🔥 Prometeu · LLM fora do Arsenal ({mod})",
            "alvo_agente": "prometeu",
            "app": None,
            "modelo_alvo": mod,
            "funcao_alvo": fn,
            "tipo_modelo_kpi": "modelo_nao_arma",
            "valor": "não equipada",
            "meta": "equipada e medida",
            "detalhe": f"Disponível no catálogo/arsenal ({fn}), ainda não instalada no volume de modelos",
            "pergunta_custom": (
                f"🔥 Prometeu, por que a LLM `{mod}` (candidata para `{fn}`) ainda não virou uma arma equipada e testada na Arena?"
            ),
            "ok": False,
            "severidade": "atencao" if fn == "catalogo" else "critica",
            "veredito_obj": "ATENCAO" if fn == "catalogo" else "RUIM",
        })

    return kpis


def coletar_todos_kpis(pan: dict[str, Any] | None = None) -> dict[str, Any]:
    """Lê TODAS as métricas (SLOs) dos Guardiões, Semideuses, Modelos/Arsenal, Arquitetura e Fila N2 numa lista unificada."""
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

    # Maturidade 0..5 (100 métricas) de cada Agente do Gateway (Olimpo + 14 Guardiões)
    try:
        from . import maturidade_agentes
        alvos_mat: list[tuple[str, str, str, Any]] = [
            (
                "olimpo",
                "Olimpo",
                "👑",
                (snap.get("resumo_global") or {}).get("maturidade_olimpo")
                or maturidade_agentes.obter_maturidade_agente_salva("olimpo"),
            )
        ]
        for a in snap.get("agentes") or []:
            aid = str(a.get("id") or "")
            if aid:
                alvos_mat.append((
                    aid,
                    str(a.get("nome") or aid),
                    str(a.get("icone") or "⚡"),
                    a.get("maturidade") or maturidade_agentes.obter_maturidade_agente_salva(aid),
                ))
        for aid, nome_ag, ic_ag, mat_a in alvos_mat:
            if not mat_a:
                continue
            nv_i = int(mat_a.get("nivel_int") or 0)
            nota_m = float(mat_a.get("nota_pct") or 0.0)
            m_ok = int(mat_a.get("metricas_ok") or 0)
            pior = mat_a.get("pior_dimensao") or {}
            alav = (mat_a.get("alavancas") or [{}])[0] if mat_a.get("alavancas") else {}
            ok_m = nota_m >= 75.0
            sev_m = "ok" if ok_m else ("critica" if nv_i <= 2 else "atencao")
            kpis.append({
                "kpi_id": f"agente:{aid}:maturidade",
                "kpi_nome": f"{ic_ag} {nome_ag} · Maturidade (100 métricas)",
                "alvo_agente": aid,
                "app": None,
                "valor": f"Nível {nv_i}/5 ({nota_m}% · {m_ok}/100)",
                "meta": ">= Nível 4 (75%)",
                "detalhe": (
                    f"Pior dimensão: {pior.get('id', '-')} {pior.get('nome', '')} ({pior.get('nota_pct', 0)}%)"
                    + (f" · Próxima alavanca: {alav.get('codigo', '')} {alav.get('nome', '')}" if alav else "")
                ),
                "pergunta_custom": (
                    f"👑 Olimpo, por que {ic_ag} {nome_ag} ({aid}) está no Nível {nv_i}/5 "
                    f"({nota_m}%, {m_ok}/100 métricas OK), com pior dimensão em "
                    f"{pior.get('id', '-')} {pior.get('nome', '')} ({pior.get('nota_pct', 0)}%)? "
                    f"Como corrigir `{alav.get('codigo', 'M001')}` ({alav.get('nome', '')}) em N1 antes de escalar ao N2?"
                ),
                "ok": ok_m,
                "severidade": sev_m,
                "veredito_obj": "BOM" if ok_m else ("RUIM" if sev_m == "critica" else "ATENCAO"),
            })
    except Exception:
        pass

    # SLOs & Maturidade (100 métricas) da 🌈 Íris (mensageira externa)
    try:
        from . import iris, iris_metricas
        av_i = iris.slos_agente()
        for s in av_i.get("slos") or []:
            ok = bool(s.get("ok"))
            sev = str(s.get("severidade") or ("ok" if ok else "atencao"))
            kpis.append({
                "kpi_id": f"iris:{s.get('id')}",
                "kpi_nome": f"🌈 Íris · {s.get('nome', '')}".strip(),
                "alvo_agente": "iris",
                "app": None,
                "valor": f"{s.get('valor')}{s.get('unidade', '')}",
                "meta": str(s.get("meta") or ""),
                "detalhe": str(s.get("detalhe") or ""),
                "ok": ok,
                "severidade": sev,
                "veredito_obj": "BOM" if ok else ("RUIM" if sev == "critica" else "ATENCAO"),
            })
        mat_i = iris_metricas.obter_maturidade_iris_salva()
        if mat_i:
            nv_i = int(mat_i.get("nivel_int") or 0)
            nota_m = float(mat_i.get("nota_pct") or 0.0)
            m_ok = int(mat_i.get("metricas_ok") or 0)
            ok_m = nota_m >= 75.0
            sev_m = "ok" if ok_m else ("critica" if nv_i <= 2 else "atencao")
            kpis.append({
                "kpi_id": "agente:iris:maturidade",
                "kpi_nome": "🌈 Íris · Maturidade (100 métricas)",
                "alvo_agente": "iris",
                "app": None,
                "valor": f"Nível {nv_i}/5 ({nota_m}% · {m_ok}/100)",
                "meta": ">= Nível 4 (75%)",
                "detalhe": f"{m_ok}/100 métricas OK",
                "ok": ok_m,
                "severidade": sev_m,
                "veredito_obj": "BOM" if ok_m else ("RUIM" if sev_m == "critica" else "ATENCAO"),
            })
    except Exception:
        pass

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

        # Maturidade 0..5 (100 métricas) do Semideus — Sócrates cobra quem está abaixo do Nível 4 (75%)!
        try:
            from . import maturidade_semideuses
            mat_s = sm.get("maturidade") or maturidade_semideuses.obter_maturidade_salva(app)
            if mat_s:
                nv_i = int(mat_s.get("nivel_int") or 0)
                nota_m = float(mat_s.get("nota_pct") or 0.0)
                m_ok = int(mat_s.get("metricas_ok") or 0)
                pior = mat_s.get("pior_dimensao") or {}
                alav = (mat_s.get("alavancas") or [{}])[0] if mat_s.get("alavancas") else {}
                ok_m = nota_m >= 75.0
                sev_m = "ok" if ok_m else ("critica" if nv_i <= 2 else "atencao")
                kpis.append({
                    "kpi_id": f"semideus:{app}:maturidade",
                    "kpi_nome": f"{sm.get('icone', '⚔️')} {sm.get('nome', app)} ({app}) · Maturidade (100 métricas)",
                    "alvo_agente": "semideus",
                    "app": app,
                    "valor": f"Nível {nv_i}/5 ({nota_m}% · {m_ok}/100)",
                    "meta": ">= Nível 4 (75%)",
                    "detalhe": (
                        f"Pior dimensão: {pior.get('id', '-')} {pior.get('nome', '')} ({pior.get('nota_pct', 0)}%)"
                        + (f" · Próxima ação: {alav.get('codigo', '')} {alav.get('nome', '')}" if alav else "")
                    ),
                    "pergunta_custom": (
                        f"👑 Olimpo, por que {sm.get('icone', '⚔️')} {sm.get('nome', app)} ({app}) está no "
                        f"Nível {nv_i}/5 ({nota_m}%, {m_ok}/100 métricas OK), com pior dimensão em "
                        f"{pior.get('id', '-')} {pior.get('nome', '')} ({pior.get('nota_pct', 0)}%)? "
                        f"Qual card SDD será aberto hoje para corrigir `{alav.get('codigo', 'M001')}` ({alav.get('nome', '')})?"
                    ),
                    "ok": ok_m,
                    "severidade": sev_m,
                    "veredito_obj": "BOM" if ok_m else ("RUIM" if sev_m == "critica" else "ATENCAO"),
                })
        except Exception:
            pass

    # Maturidade dos Agentes Complementares/Autônomos, Camadas (N2/N3), Hércules e Auto-Embarcados no Ômega
    try:
        from . import omega
        extras_ids = ("hercules", "hercules_perf", "cura", "iolau", "zeus", "conselho_n2", "oraculo_n3")
        vistos_m = {a.get("id") for a in (snap.get("agentes") or []) if a.get("id")} | {"olimpo", "iris"}
        for aid_e in extras_ids:
            if aid_e in vistos_m:
                continue
            row_e = db.one(
                "SELECT nivel_int, nota_pct, metricas_ok, total_metricas, dimensoes_json, alavancas_json FROM agente_maturidade WHERE agente=?",
                (aid_e,),
            )
            if not row_e:
                continue
            nv_i = int(row_e.get("nivel_int") or 0)
            nota_m = float(row_e.get("nota_pct") or 0.0)
            m_ok = int(row_e.get("metricas_ok") or 0)
            m_tot = int(row_e.get("total_metricas") or 100)
            ok_m = nota_m >= 75.0
            sev_m = "ok" if ok_m else ("critica" if nv_i <= 2 else "atencao")
            kpis.append({
                "kpi_id": f"agente:{aid_e}:maturidade",
                "kpi_nome": f"⚡ {aid_e} · Maturidade ({m_tot} métricas)",
                "alvo_agente": aid_e,
                "app": None,
                "valor": f"Nível {nv_i}/5 ({nota_m}% · {m_ok}/{m_tot})",
                "meta": ">= Nível 4 (75%)",
                "detalhe": f"{m_ok}/{m_tot} métricas OK",
                "ok": ok_m,
                "severidade": sev_m,
                "veredito_obj": "BOM" if ok_m else ("RUIM" if sev_m == "critica" else "ATENCAO"),
            })
        om_res = omega.obter_omega_resumo_salvo(max_age_s=86400.0)
        if om_res:
            nv_om = int(om_res.get("nivel_int") or 0)
            nota_om = float(om_res.get("nota_pct") or 0.0)
            ok_om = nota_om >= 75.0
            sev_om = "ok" if ok_om else ("critica" if nv_om <= 2 else "atencao")
            pior_p = om_res.get("pior_pilar") or {}
            top_al = om_res.get("top_alavanca") or {}
            kpis.append({
                "kpi_id": "omega:global:maturidade",
                "kpi_nome": "Ω Ômega · Maturidade Superior do Ecossistema (0–100%)",
                "alvo_agente": "olimpo",
                "app": None,
                "valor": f"Nível {nv_om}/5 ({nota_om}% · {om_res.get('metricas_ok', 0)}/{om_res.get('total_metricas', 0)})",
                "meta": ">= 75% (Nível 4)",
                "detalhe": (
                    f"{om_res.get('agentes_conformes', 0)}/{om_res.get('total_entidades', 0)} conformes >=100 · "
                    f"Pior pilar: {pior_p.get('nome', '-')} ({pior_p.get('nota_pct', 0)}%)"
                ),
                "pergunta_custom": (
                    f"👑 Olimpo, por que a métrica superior Ω Ômega está em {nota_om}% (Nível {nv_om}/5)? "
                    f"Como destravar `{top_al.get('codigo', '-')}` em `{top_al.get('entidade', '-')}` "
                    f"(ganho +{top_al.get('ganho_omega_pct', 0)}% no Ômega)?"
                ),
                "ok": ok_om,
                "severidade": sev_om,
                "veredito_obj": "BOM" if ok_om else ("RUIM" if sev_om == "critica" else "ATENCAO"),
            })
    except Exception:
        pass

    # Nêmesis: veracidade das métricas Ω Ômega (falsos verdes, AST bypass e contradições)
    try:
        from . import nemesis
        aud_met = nemesis.obter_auditoria_metricas_salva()
        if aud_met:
            conf_pct = float(aud_met.get("confiabilidade_pct") or 0.0)
            fv_n = int(aud_met.get("falsos_verdes") or 0)
            fvm_n = int(aud_met.get("falsos_vermelhos") or 0)
            ok_aud = conf_pct >= 95.0 and fv_n == 0 and fvm_n == 0
            sev_aud = "ok" if ok_aud else ("critica" if (fv_n > 0 or conf_pct < 90.0) else "atencao")
            kpis.append({
                "kpi_id": "nemesis:auditoria_metricas",
                "kpi_nome": "⚖️ Nêmesis · Confiabilidade & Veracidade das Métricas Ω",
                "alvo_agente": "nemesis",
                "app": None,
                "valor": f"{conf_pct}% ({fv_n} falso(s) verde(s))",
                "meta": ">= 95% e 0 falsos verdes",
                "detalhe": (
                    f"{aud_met.get('verdes_confiaveis', 0)}/{aud_met.get('verdes_totais', 0)} verdes confiáveis · "
                    f"hardcoded={aud_met.get('hardcoded_true', 0)} · contradições={aud_met.get('contradicoes', 0)} · falsos_vermelhos={fvm_n}"
                ),
                "ok": ok_aud,
                "severidade": sev_aud,
                "veredito_obj": "BOM" if ok_aud else ("RUIM" if sev_aud == "critica" else "ATENCAO"),
            })
    except Exception:
        pass

    # Mnemosine: cobertura integral real do OpenMetadata (bancos, tabelas, pipelines e glossário Ω)
    try:
        from . import mnemosine
        s_mn = mnemosine.coletar_saude(max_age_s=60.0)
        aud_r = s_mn.get("auditoria_real") or {}
        if aud_r:
            cob_tot = float(s_mn.get("cobertura_total_pct") or 0.0)
            tudo_ok = bool(s_mn.get("om_online")) and cob_tot >= 100.0 and bool(s_mn.get("tudo_no_catalogo"))
            sev_mn = "ok" if tudo_ok else ("critica" if cob_tot < 80.0 else "atencao")
            kpis.append({
                "kpi_id": "mnemosine:cobertura_integral",
                "kpi_nome": "📜 Mnemosine · Cobertura Real no Catálogo OpenMetadata",
                "alvo_agente": "mnemosine",
                "app": None,
                "valor": f"{cob_tot}% ({s_mn.get('tabelas_no_om', 0)}/{s_mn.get('tabelas_pg_total', 0)} tabs)",
                "meta": "= 100%",
                "detalhe": (
                    f"{s_mn.get('bancos_completos_om', 0)}/{s_mn.get('bancos_pg_total', 0)} bancos · "
                    f"glossário Ω={'ok' if s_mn.get('glossario_omega_ok') else 'pendente'}"
                ),
                "ok": tudo_ok,
                "severidade": sev_mn,
                "veredito_obj": "BOM" if tudo_ok else ("RUIM" if sev_mn == "critica" else "ATENCAO"),
            })
    except Exception:
        pass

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

    # Também audita TODOS os modelos disponíveis, notas baixas na Arena e histórico antigo contra o 🔥 Prometeu!
    try:
        kpis.extend(coletar_kpis_modelos_arsenal())
    except Exception as e:
        log.debug("Sócrates erro ao coletar KPIs de modelos/arsenal: %s", e)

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
    pergunta_padrao = str(kpi.get("pergunta_custom") or "").strip() or (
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


def _numero(valor: Any) -> float | None:
    m = re.search(r"-?\d+(?:\.\d+)?", str(valor or ""))
    return float(m.group()) if m else None


def _piorou(antes: dict[str, Any], kpi: dict[str, Any]) -> bool:
    """Piora de 10% ou mais no sentido da meta, ou de ATENCAO para RUIM."""
    if antes["veredito"] == "ATENCAO" and kpi.get("veredito_obj") == "RUIM":
        return True
    a, b = _numero(antes["valor_atual"]), _numero(kpi.get("valor"))
    meta = str(kpi.get("meta") or "").strip()
    if a is None or b is None or a == b:
        return False
    if meta.startswith(">"):
        return b < a - abs(a) * 0.1
    if meta.startswith(("<", "=")):
        return b > a + abs(a) * 0.1
    return False


def _pergunta_de_volta(antes: dict[str, Any] | None, kpi: dict[str, Any]) -> tuple[bool, str]:
    """(cobrar agora?, pergunta). Pergunta vazia = primeira vez, vale a pergunta normal."""
    if antes is None:
        return True, ""
    idade = time.time() - float(antes["criado_em"])
    nome, agente, valor = kpi["kpi_nome"], kpi["alvo_agente"], kpi["valor"]
    feito = str(antes.get("acao_n1") or "nada registrado").strip()[:70]
    if _piorou(antes, kpi):
        return True, f"{agente}, '{nome[:60]}' piorou: {antes['valor_atual']} → {valor}. O que mudou desde '{feito}'?"
    if antes.get("status") == "resolvido_n1" and idade >= PROVA_APOS_S:
        return True, f"{agente}, você deu '{nome[:60]}' por resolvido, mas está em {valor} (meta {kpi['meta']}). Cadê a prova?"
    espera = REPETIR_APOS_S if antes.get("status") == "cobrado_n2" else ANDAMENTO_APOS_S
    if antes.get("status") != "resolvido_n1" and idade >= espera:
        return True, (f"{agente}, '{nome[:50]}' segue em {valor}. Você fez '{feito}': por que não funcionou "
                      "e o que vai ser diferente agora?")
    return False, ""


def _ultimas_cobrancas() -> dict[str, dict[str, Any]]:
    linhas = db.query(
        "SELECT kpi_id, veredito, valor_atual, status, acao_n1, criado_em FROM socrates_interrogatorios "
        "WHERE criado_em > ? ORDER BY criado_em",
        (time.time() - max(86400, 2 * REPETIR_APOS_S),),
    )
    return {r["kpi_id"]: r for r in linhas}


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

        ultimas = _ultimas_cobrancas()
        for kpi in alvos:
            # decide antes de chamar o modelo: queixa repetida não gasta fila
            cobrar, de_volta = _pergunta_de_volta(ultimas.get(kpi["kpi_id"][:100]), kpi)
            if not cobrar:
                continue
            julg = julgar_kpi(kpi, usar_llm=usar_llm, pedir=pedir)
            if julg["veredito"] == "BOM":
                continue
            if de_volta:  # a volta leva o histórico, que o micro-modelo não conhece
                julg["pergunta"] = de_volta[:260]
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
        # a nota do ciclo fica guardada: é o placar "Sócrates elogia X%" do Hércules (18/12/2026)
        db.kv_set("socrates_nota", {"bons": foto["bons"], "total": foto["total_kpis"], "ts": fim})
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
