"""Dashboard/métricas em tempo real do pipeline SDLC."""
import time
import json
from collections import defaultdict
from . import db, audit


def coletar_metricas() -> dict:
    """Coleta métricas atuais do pipeline SDLC."""
    execucoes = db.kv_get("sdlc_execucoes") or []
    partes = db.kv_get("sdlc_partes") or []
    perfis = db.kv_get("sdlc_perfis", {})
    caixa_ultima = db.kv_get("sdlc_caixa_ultima") or []
    ultima_rodada = db.kv_get("sdlc_ultima_rodada") or {}
    agora = db.kv_get("sdlc_agora") or {}
    passos = db.kv_get("sdlc_passos") or []
    
    # Métricas por app
    por_app = defaultdict(lambda: {
        "cards_total": 0, "aprovados": 0, "falharam": 0, "aplicados": 0,
        "voltas_total": 0, "tempo_total": 0.0,
        "por_nivel": defaultdict(lambda: {"total": 0, "aprovados": 0}),
        "por_modelo": defaultdict(lambda: {"total": 0, "aprovados": 0, "tempo_medio": 0.0}),
    })
    
    for ex in execucoes:
        app = ex.get("app", "?")
        m = por_app[app]
        m["cards_total"] += 1
        if ex["status"] == "aprovado":
            m["aprovados"] += 1
        elif ex["status"] == "aplicado":
            m["aplicados"] += 1
            m["aprovados"] += 1
        else:
            m["falharam"] += 1
        m["voltas_total"] += ex.get("voltas", 0)
        m["tempo_total"] += ex.get("fim", 0) - ex.get("inicio", 0)
        nivel = ex.get("nivel", "?")
        m["por_nivel"][nivel]["total"] += 1
        if ex["status"] in ("aprovado", "aplicado"):
            m["por_nivel"][nivel]["aprovados"] += 1
        modelo = ex.get("modelo", "?")
        m["por_modelo"][modelo]["total"] += 1
        if ex["status"] in ("aprovado", "aplicado"):
            m["por_modelo"][modelo]["aprovados"] += 1
        tempo = ex.get("fim", 0) - ex.get("inicio", 0)
        if m["por_modelo"][modelo]["total"] > 0:
            m["por_modelo"][modelo]["tempo_medio"] = (
                (m["por_modelo"][modelo]["tempo_medio"] * (m["por_modelo"][modelo]["total"] - 1) + tempo)
                / m["por_modelo"][modelo]["total"]
            )
    
    # Métricas de partes (microtarefas)
    por_modelo_partes = defaultdict(lambda: {"total": 0, "ok": 0, "voltas_media": 0.0, "tempo_medio": 0.0})
    for p in partes:
        modelo = p.get("modelo", "?")
        m = por_modelo_partes[modelo]
        m["total"] += 1
        if p.get("ok"):
            m["ok"] += 1
        m["voltas_media"] = (
            (m["voltas_media"] * (m["total"] - 1) + p.get("volta", 0)) / m["total"]
        )
        m["tempo_medio"] = (
            (m["tempo_medio"] * (m["total"] - 1) + p.get("segundos", 0)) / m["total"]
        )
    
    # Taxa de sucesso por nível
    taxa_nivel = {}
    for app, data in por_app.items():
        for nivel, ndata in data["por_nivel"].items():
            if ndata["total"] > 0:
                taxa_nivel[f"{app}/{nivel}"] = round(ndata["aprovados"] / ndata["total"] * 100, 1)
    
    # Taxa de sucesso por modelo
    taxa_modelo = {}
    for app, data in por_app.items():
        for modelo, mdata in data["por_modelo"].items():
            if mdata["total"] > 0:
                taxa_modelo[f"{app}/{modelo}"] = round(mdata["aprovados"] / mdata["total"] * 100, 1)
    
    # Cards na fila (pronto-para-ia)
    from .sdlc import cards_prontos
    try:
        cards_fila = cards_prontos()
        fila_por_app = defaultdict(int)
        for c in cards_fila:
            if not c.get("erro"):
                fila_por_app[c.get("app", "?")] += 1
    except Exception:
        fila_por_app = {}
    
    # Especs processadas recentemente
    specs_recentes = caixa_ultima[-10:] if caixa_ultima else []
    
    # Estado atual
    estado_atual = {
        "app": agora.get("app"),
        "alvo": agora.get("alvo"),
        "etapa": agora.get("etapa"),
        "modelo": agora.get("modelo"),
        "volta": agora.get("volta"),
        "nota": agora.get("nota"),
        "quando": agora.get("quando"),
    }

    dora = metricas_dora()

    return {
        "timestamp": time.time(),
        "resumo": {
            "cards_total": sum(d["cards_total"] for d in por_app.values()),
            "aprovados": sum(d["aprovados"] for d in por_app.values()),
            "falharam": sum(d["falharam"] for d in por_app.values()),
            "aplicados": sum(d["aplicados"] for d in por_app.values()),
            "taxa_sucesso_global": round(
                sum(d["aprovados"] for d in por_app.values()) / max(1, sum(d["cards_total"] for d in por_app.values())) * 100, 1
            ),
            "tempo_medio_card": round(
                sum(d["tempo_total"] for d in por_app.values()) / max(1, sum(d["cards_total"] for d in por_app.values())), 1
            ),
            "voltas_media": round(
                sum(d["voltas_total"] for d in por_app.values()) / max(1, sum(d["cards_total"] for d in por_app.values())), 1
            ),
        },
        "dora": dora,
        "por_app": {k: dict(v) for k, v in por_app.items()},
        "por_modelo": dict(por_modelo_partes),
        "execucoes": execucoes[-40:],
        "taxa_por_nivel": taxa_nivel,
        "taxa_por_modelo": taxa_modelo,
        "partes_por_modelo": dict(por_modelo_partes),
        "fila_por_app": dict(fila_por_app),
        "specs_recentes": specs_recentes,
        "estado_atual": estado_atual,
        "ultima_rodada": ultima_rodada,
        "perfis_modelos": {k: len(v.get("avisos", [])) for k, v in perfis.items()},
    }


def _deploys_de_execucoes() -> list[dict]:
    """Fallback histórico a partir de `sdlc_execucoes` quando `sdlc_deploys` ainda está vazio."""
    execucoes = db.kv_get("sdlc_execucoes") or []
    eventos: list[dict] = []
    ultima_falha_por_app: dict[str, float] = {}
    for ex in sorted(execucoes, key=lambda e: float(e.get("fim") or e.get("inicio") or 0)):
        st = ex.get("status") or ""
        quando = float(ex.get("aplicado_em") or ex.get("fim") or ex.get("inicio") or 0)
        inicio = float(ex.get("inicio") or quando)
        app = ex.get("app") or "?"
        if st in ("aplicado", "aprovado"):
            rec = None
            if app in ultima_falha_por_app and quando >= ultima_falha_por_app[app]:
                rec = round(quando - ultima_falha_por_app.pop(app), 2)
            eventos.append({
                "key": ex.get("key", "?"),
                "app": app,
                "status": "aplicado",
                "quando": quando,
                "lead_time_s": round(max(0.0, quando - inicio), 2),
                "retrabalho": int(ex.get("voltas") or 1) > 1,
                "recuperacao_s": rec,
            })
        elif st in ("falhou", "falhou_seguranca", "reprovado"):
            ultima_falha_por_app[app] = quando
            eventos.append({
                "key": ex.get("key", "?"),
                "app": app,
                "status": "falhou",
                "quando": quando,
                "lead_time_s": round(max(0.0, quando - inicio), 2),
                "retrabalho": False,
                "recuperacao_s": None,
            })
    return eventos


def metricas_dora(deploys: list | None = None, janela_dias: int = 7, agora: float | None = None) -> dict:
    """Calcula as 5 métricas oficiais DORA (2024-2025) sobre eventos `sdlc_deploys` (ou fallback histórico)."""
    now = time.time() if agora is None else float(agora)
    corte = now - janela_dias * 86400
    if deploys is None:
        eventos = db.kv_get("sdlc_deploys") or []
        fonte = "sdlc_deploys"
        if not eventos:
            eventos = _deploys_de_execucoes()
            fonte = "sdlc_execucoes"
    else:
        eventos = deploys
        fonte = "parametro"
    recentes = [e for e in eventos if float(e.get("quando") or 0) >= corte]

    aplicados = [e for e in recentes if e.get("status") == "aplicado"]
    falhos = [e for e in recentes if e.get("status") in ("falhou", "revertido")]
    total = len(aplicados) + len(falhos)

    lead_times = [float(e["lead_time_s"]) for e in aplicados if e.get("lead_time_s") is not None]
    recuperacoes = [float(e["recuperacao_s"]) for e in aplicados if e.get("recuperacao_s") is not None]
    retrabalhos = [e for e in aplicados if e.get("retrabalho")]

    return {
        "janela_dias": janela_dias,
        "fonte": fonte,
        "amostra": total,
        "deployment_frequency": len(aplicados),
        "deployment_frequency_por_dia": round(len(aplicados) / max(1, janela_dias), 2),
        "change_lead_time_s": round(sum(lead_times) / len(lead_times), 1) if lead_times else 0.0,
        "failed_deployment_recovery_time_s": round(sum(recuperacoes) / len(recuperacoes), 1) if recuperacoes else 0.0,
        "change_fail_rate_pct": round(len(falhos) / total * 100, 1) if total else 0.0,
        "deployment_rework_rate_pct": round(len(retrabalhos) / len(aplicados) * 100, 1) if aplicados else 0.0,
    }


def metricas_por_epico(jira_epic: str) -> dict:
    """Métricas filtradas por épico Jira."""
    execucoes = db.kv_get("sdlc_execucoes") or []
    # Filtra por app que tem esse épico
    from . import registry
    apps_com_epico = [a["name"] for a in registry.all_apps() if a.get("manifest", {}).get("jira_epic") == jira_epic]
    
    cards = [e for e in execucoes if e.get("app") in apps_com_epico]
    aprovados = [c for c in cards if c["status"] in ("aprovado", "aplicado")]
    
    return {
        "epico": jira_epic,
        "apps": apps_com_epico,
        "total": len(cards),
        "aprovados": len(aprovados),
        "taxa": round(len(aprovados) / max(1, len(cards)) * 100, 1) if cards else 0,
        "nota_controle": round(len(aprovados) / max(1, len(cards)) * 10, 1) if cards else 0,  # nota 0-10
    }


def exportar_prometheus() -> str:
    """Exporta métricas no formato Prometheus."""
    m = coletar_metricas()
    linhas = []
    
    # Resumo global
    for k, v in m["resumo"].items():
        linhas.append(f'sdlc_{k} {v}')

    # 5 métricas DORA
    for k, v in (m.get("dora") or {}).items():
        if isinstance(v, (int, float)):
            linhas.append(f'sdlc_dora_{k} {v}')

    # Métricas de eficácia e controle do Atlas + N2
    try:
        from . import atlas
        ef = atlas.metricas_eficiencia()
        for k in ("solucao_atlas_pct", "delegacao_n2_pct", "solucao_n2_pct",
                  "atlas_resolveu_sozinho", "ocorrencias_delegadas", "n2_concluidas", "n2_total"):
            if ef.get(k) is not None:
                linhas.append(f'atlas_{k} {ef[k]}')
        mc_at = atlas.metricas_controle(ef=ef)
        for k in ("erros_ativos", "erros_aguardando", "ocorrencias_abertas", "ocorrencias_em_erro",
                  "ocorrencias_obsoletas_abertas", "reincidencia_parte_falha_24h", "n2_atlas_pendentes",
                  "n2_codigo_pendentes", "nota_slos_pct"):
            if mc_at.get(k) is not None:
                linhas.append(f'atlas_{k} {mc_at[k]}')
        linhas.append(f'atlas_saude_infra_ok {1 if mc_at.get("saude_infra_ok") else 0}')
        linhas.append(f'atlas_melhorias_atualizadas {1 if mc_at.get("melhorias_atualizadas") else 0}')
    except Exception:
        pass

    # Métricas de controle do Cérbero (Fila de IA, RAM, zumbis, N2)
    try:
        from . import cerbero
        mc = cerbero.metricas_controle()
        for k in ("saude_fila_pct", "nota_slos_pct", "taxa_sucesso_fila_24h_pct", "taxa_timeout_24h_pct",
                  "espera_media_fila_s", "espera_p95_s", "latencia_media_s", "throughput_por_hora",
                  "autocura_cerbero_pct", "delegacao_n2_pct", "solucao_n2_pct",
                  "zumbis_processos_mortos", "zumbis_tarefas_limpas", "travamentos_destravados",
                  "ram_liberada_total_gb"):
            if mc.get(k) is not None:
                linhas.append(f'cerbero_{k} {mc[k]}')
    except Exception:
        pass

    # Métricas de controle do Odisseu (Jira → Esteira SDLC + N2)
    try:
        from . import odisseu
        mo = odisseu.metricas_controle()
        for k in ("cards_inspecionados", "cards_ja_prontos", "precisaram_ajuste",
                  "ajustados_sozinho", "delegados", "solucao_odisseu_pct",
                  "delegacao_n2_pct", "solucao_n2_pct", "prontidao_geral_pct"):
            if mo.get(k) is not None:
                linhas.append(f'odisseu_{k} {mo[k]}')
    except Exception:
        pass

    # Métricas de controle do restante do Panteão (Héstia, Égide, Hermes, Prometeu)
    try:
        from . import panteao
        est_pan = panteao.estado_completo_panteao()
        for a in est_pan.get("agentes") or []:
            if a.get("nota_slos_pct") is not None:
                linhas.append(f'{a["id"]}_nota_slos_pct {a["nota_slos_pct"]}')
        rg_pan = est_pan.get("resumo_global") or {}
        if rg_pan.get("score_arquitetura_pct") is not None:
            linhas.append(f'arquitetura_score_pct {rg_pan["score_arquitetura_pct"]}')
        from . import demeter
        linhas.append(f'bancos_saude_pct {demeter.coletar_saude().get("score_bancos_pct", 0)}')
        for ag in ("hestia", "egide", "hermes", "prometeu", "argos", "mnemosine", "nemesis", "arquimedes", "demeter", "socrates"):
            mp = panteao.metricas_agente(ag)
            for k in ("total_incidentes", "resolvidos_sozinho", "solucao_pct",
                      "delegacao_n2_pct", "solucao_n2_pct", "n2_pendentes", "n2_concluidas"):
                if mp.get(k) is not None:
                    linhas.append(f'{ag}_{k} {mp[k]}')
    except Exception:
        pass

    # Métricas da 🌈 Íris (Mensageira Externa & Prioridade Total)
    try:
        from . import iris, iris_metricas
        est_i = iris.estado_completo()
        mi = est_i.get("metricas") or {}
        for k in ("cards_total", "cards_ativos", "cards_concluidos", "confirmados_zeus",
                  "rebaixados_zeus", "assumidos_odisseu", "sem_comentario_sla",
                  "cobertura_sla_pct", "zeus_aprovacao_pct", "roteamento_app_pct", "taxa_entrega_pct"):
            if mi.get(k) is not None:
                linhas.append(f'iris_{k} {mi[k]}')
        if est_i.get("nota_slos_pct") is not None:
            linhas.append(f'iris_nota_slos_pct {est_i["nota_slos_pct"]}')
        mat_i = est_i.get("maturidade") or iris_metricas.obter_maturidade_iris_salva()
        if mat_i and mat_i.get("nota_pct") is not None:
            linhas.append(f'iris_maturidade_pct {mat_i["nota_pct"]}')
    except Exception:
        pass

    # Métricas de controle dos Semideuses (chat + milagres criados no Jira)
    try:
        from . import semideuses
        ms = semideuses.metricas_controle()
        for k in ("milagres_total", "enviados_jira", "em_esteira", "concluidos", "falhou",
                  "nota_odisseu_media", "aprovados_odisseu_pct", "concluidos_esteira_pct", "conversas_total",
                  "incidentes_total", "autocuras", "autocura_pct", "delegacoes_n2", "delegacao_n2_pct", "solucao_n2_pct"):
            if ms.get(k) is not None:
                linhas.append(f'semideuses_{k} {ms[k]}')
    except Exception:
        pass
    
    # Por app
    for app, data in m["por_app"].items():
        for k, v in data.items():
            if isinstance(v, (int, float)):
                linhas.append(f'sdlc_app_{k}{{app="{app}"}} {v}')
    
    # Taxa por nível
    for k, v in m["taxa_por_nivel"].items():
        linhas.append(f'sdlc_taxa_nivel{{chave="{k}"}} {v}')
    
    # Taxa por modelo
    for k, v in m["taxa_por_modelo"].items():
        linhas.append(f'sdlc_taxa_modelo{{chave="{k}"}} {v}')
    
    # Fila
    for app, count in m["fila_por_app"].items():
        linhas.append(f'sdlc_fila{{app="{app}"}} {count}')
    
    return "\n".join(linhas) + "\n"


def html_dashboard() -> str:
    """Gera HTML simples do dashboard."""
    m = coletar_metricas()
    html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>SDLC Pipeline Dashboard</title>
    <meta charset="utf-8">
    <meta http-equiv="refresh" content="30">
    <style>
        body {{ font-family: system-ui, sans-serif; margin: 20px; background: #1a1a2e; color: #eee; }}
        h1 {{ color: #ff6b35; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }}
        .card {{ background: #16213e; padding: 16px; border-radius: 8px; border: 1px solid #0f3460; }}
        .metric {{ display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #0f3460; }}
        .metric:last-child {{ border-bottom: none; }}
        .label {{ color: #aaa; }}
        .value {{ font-weight: bold; color: #ff6b35; }}
        .good {{ color: #00d084; }}
        .bad {{ color: #ff4757; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
        th, td {{ padding: 8px; text-align: left; border-bottom: 1px solid #0f3460; }}
        th {{ color: #aaa; font-weight: normal; }}
        .estado {{ background: #0f3460; padding: 12px; border-radius: 8px; margin-bottom: 20px; }}
    </style>
</head>
<body>
    <h1>🏗️ SDLC Pipeline Dashboard</h1>
    <div class="estado">
        <strong>Estado atual:</strong> {(m['estado_atual'].get('etapa') or 'parado').upper()} | 
        App: {m['estado_atual'].get('app') or '—'} | 
        Card: {m['estado_atual'].get('alvo') or '—'} | 
        Modelo: {m['estado_atual'].get('modelo') or '—'} | 
        Volta: {m['estado_atual'].get('volta') or 0}
    </div>
    
    <div class="grid">
        <div class="card">
            <h3>📊 Resumo Global</h3>
            <div class="metric"><span class="label">Total de cards</span><span class="value">{m['resumo']['cards_total']}</span></div>
            <div class="metric"><span class="label">Aprovados</span><span class="value good">{m['resumo']['aprovados']}</span></div>
            <div class="metric"><span class="label">Aplicados</span><span class="value good">{m['resumo']['aplicados']}</span></div>
            <div class="metric"><span class="label">Falharam</span><span class="value bad">{m['resumo']['falharam']}</span></div>
            <div class="metric"><span class="label">Taxa de sucesso</span><span class="value">{m['resumo']['taxa_sucesso_global']}%</span></div>
            <div class="metric"><span class="label">Tempo médio/card</span><span class="value">{m['resumo']['tempo_medio_card']:.1f}s</span></div>
            <div class="metric"><span class="label">Voltas média</span><span class="value">{m['resumo']['voltas_media']:.1f}</span></div>
        </div>
        
        <div class="card">
            <h3>📈 Métricas DORA ({m['dora']['janela_dias']}d)</h3>
            <div class="metric"><span class="label">Deployment Frequency</span><span class="value">{m['dora']['deployment_frequency']} ({m['dora']['deployment_frequency_por_dia']}/dia)</span></div>
            <div class="metric"><span class="label">Change Lead Time</span><span class="value">{m['dora']['change_lead_time_s']:.1f}s</span></div>
            <div class="metric"><span class="label">Recovery Time (MTTR)</span><span class="value">{m['dora']['failed_deployment_recovery_time_s']:.1f}s</span></div>
            <div class="metric"><span class="label">Change Fail Rate</span><span class="value">{m['dora']['change_fail_rate_pct']}%</span></div>
            <div class="metric"><span class="label">Deployment Rework Rate</span><span class="value">{m['dora']['deployment_rework_rate_pct']}%</span></div>
        </div>
        
        <div class="card">
            <h3>📋 Fila (pronto-para-ia)</h3>
            {"" if not m["fila_por_app"] else "".join(f'<div class="metric"><span class="label">{app}</span><span class="value">{count}</span></div>' for app, count in m["fila_por_app"].items())}
            <div class="metric"><span class="label">Total na fila</span><span class="value">{sum(m["fila_por_app"].values())}</span></div>
        </div>
        
        <div class="card">
            <h3>🎯 Taxa por Nível</h3>
            {"" if not m["taxa_por_nivel"] else "".join(f'<div class="metric"><span class="label">{k}</span><span class="value">{"good" if v >= 80 else "bad" if v < 50 else ""}">{v}%</span></div>' for k, v in m["taxa_por_nivel"].items())}
        </div>
        
        <div class="card">
            <h3>🤖 Taxa por Modelo</h3>
            {"" if not m["taxa_por_modelo"] else "".join(f'<div class="metric"><span class="label">{k}</span><span class="value">{"good" if v >= 80 else "bad" if v < 50 else ""}">{v}%</span></div>' for k, v in m["taxa_por_modelo"].items())}
        </div>
    </div>
    
    <div class="card" style="margin-top: 20px;">
        <h3>📦 Por App</h3>
        <table>
            <tr><th>App</th><th>Total</th><th>Aprovados</th><th>Falharam</th><th>Taxa</th><th>Tempo médio</th><th>Voltas</th></tr>
            {"".join(f'<tr><td>{app}</td><td>{d["cards_total"]}</td><td class="good">{d["aprovados"]}</td><td class="bad">{d["falharam"]}</td><td>{round(d["aprovados"]/max(1,d["cards_total"])*100,1)}%</td><td>{round(d["tempo_total"]/max(1,d["cards_total"]),1)}s</td><td>{round(d["voltas_total"]/max(1,d["cards_total"]),1)}</td></tr>' for app, d in m["por_app"].items())}
        </table>
    </div>
    
    <div class="card" style="margin-top: 20px;">
        <h3>🔬 Partes (microtarefas) por Modelo</h3>
        <table>
            <tr><th>Modelo</th><th>Total</th><th>OK</th><th>Taxa</th><th>Voltas méd.</th><th>Tempo méd.</th></tr>
            {"".join(f'<tr><td>{modelo}</td><td>{d["total"]}</td><td class="good">{d["ok"]}</td><td>{round(d["ok"]/max(1,d["total"])*100,1)}%</td><td>{round(d["voltas_media"],1)}</td><td>{round(d["tempo_medio"],1)}s</td></tr>' for modelo, d in m["partes_por_modelo"].items())}
        </table>
    </div>
    
    <div class="card" style="margin-top: 20px;">
        <h3>📄 Specs Recentes (caixa)</h3>
        <table>
            <tr><th>App</th><th>Spec</th><th>Cards</th><th>Erro</th></tr>
            {"".join(f'<tr><td>{s["app"]}</td><td>{s["spec"]}</td><td>{len(s["cards"])}</td><td>{s["erro"] or "—"}</td></tr>' for s in m["specs_recentes"])}
        </table>
    </div>
    
    <div class="card" style="margin-top: 20px;">
        <h3>⚠️ Perfis de Modelos (avisos acumulados)</h3>
        <table>
            <tr><th>Modelo</th><th>Avisos</th></tr>
            {"".join(f'<tr><td>{modelo}</td><td>{count}</td></tr>' for modelo, count in m["perfis_modelos"].items())}
        </table>
    </div>
</body>
</html>
"""
    return html


def cli():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "prometheus":
        print(exportar_prometheus())
    elif len(sys.argv) > 1 and sys.argv[1] == "html":
        print(html_dashboard())
    elif len(sys.argv) > 1 and sys.argv[1] == "epico":
        print(json.dumps(metricas_por_epico(sys.argv[2]), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(coletar_metricas(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    cli()