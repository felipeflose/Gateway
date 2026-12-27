"""Olimpo — Agente Master Orquestrador do Panteão, Semideuses e Arsenal (integração direta com OpenBot).

Papel:
  - Enxerga TUDO o que acontece no Mac Mini em tempo real (10 Guardiões N1, 10 Parceiros N2, 5 Semideuses,
    6 SLOs da Fila de IA, RAM/Swap, DORA e Arsenal de Armas/LLMs).
  - Recebe pedidos em linguagem natural pelo OpenBot ou pelo painel do Gateway (`👑 Olimpo`).
  - Entende a intenção e delega imediatamente para o agente certo (Guardião, Semideus ou fila N2),
    devolvendo um relato claro em Português do Brasil.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any

from . import (
    argos,
    arquimedes,
    arsenal,
    atlas,
    audit,
    cerbero,
    db,
    demeter,
    egide,
    hermes,
    hestia,
    iris,
    jano_guardiao,
    caronte,
    mnemosine,
    nemesis,
    odisseu,
    panteao,
    prometeu,
    sdlc_metricas,
    semideuses,
    socrates,
    zeus_haiku,
    zeus_pedido,
)

log = logging.getLogger("gateway.olimpo")

CATEGORIA = "olimpo"
PRIORIDADE = 1  # P1: interativo com o operador/OpenBot

_GUARDIOES_MOD = {
    "cerbero": cerbero,
    "odisseu": odisseu,
    "atlas": atlas,
    "hestia": hestia,
    "egide": egide,
    "hermes": hermes,
    "prometeu": prometeu,
    "argos": argos,
    "mnemosine": mnemosine,
    "nemesis": nemesis,
    "jano": jano_guardiao,
    "caronte": caronte,
    "arquimedes": arquimedes,
    "demeter": demeter,
    "socrates": socrates,
    "iris": iris,
}

_ALIASES_APPS = {
    "falador": ("falador", "orfeu", "video", "vídeo", "short", "copa", "remotion"),
    "investigador": ("investigador", "perseu", "reel", "reels", "instagram video"),
    "pilulas": ("pilulas", "pílulas", "pegaso", "pégaso", "instagram", "bncc"),
    "obsidian-graph": ("obsidian", "dedalo", "dédalo", "grafo", "notas"),
    "gateway": ("gateway", "quiron", "quíron"),
    "mac-mini": ("mac-mini", "mac mini", "macmini", "talos", "swap"),
}


def resumo_executivo() -> dict[str, Any]:
    """Snapshot completo do ecossistema inteiro + texto executivo pronto para o OpenBot ou painel."""
    pan = panteao.estado_completo_panteao()
    cerb = cerbero.estado_completo()
    dora = sdlc_metricas.metricas_dora(janela_dias=7)
    armas = pan.get("arsenal") or arsenal.inventario_arsenal()
    rg = pan.get("resumo_global") or {}

    agentes = pan.get("agentes") or []
    semis = pan.get("semideuses") or []
    dels_pend = [d for d in (pan.get("delegacoes") or []) if d.get("status") in ("pendente", "em_andamento")]
    mem = cerb.get("memoria") or {}
    fila = cerb.get("fila") or {}
    slos_fila = cerb.get("slos") or []

    n2_off = pan.get("n2_offline") or {}
    linhas = [
        f"👑 **Panorama ao vivo do Olimpo** (Metas globais: **{rg.get('nota_slos_global_pct', 0)}%** · Arquitetura: **{rg.get('score_arquitetura_pct', 0)}%** · {rg.get('ativos', 0)}/{rg.get('total_agentes', 14)} guardiões ativos)",
        f"🧠 **Memória & Fila de IA:** RAM livre {mem.get('livre_gb', 0):.1f}/{mem.get('total_gb', 16):.0f} GB · Swap {mem.get('swap_gb', 0):.1f} GB · Fila: {'1 rodando (' + str((fila.get('ativa') or {}).get('model', '')) + ')' if fila.get('ativa') else 'livre'} · {fila.get('na_fila', 0)} esperando",
    ]
    tit = armas.get("titular")
    if tit:
        linhas.append(f"⚔️ **Arma Titular (Prometeu):** {tit['icone']} {tit['nome']} (`{tit['modelo']}` · {tit['faixa']})")

    violados_fila = [s for s in slos_fila if not s.get("ok")]
    if violados_fila:
        linhas.append("⚠️ **SLOs da Fila fora da meta:** " + " · ".join(f"{s['nome']}={s['valor']}{s['unidade']} (meta {s['meta']})" for s in violados_fila))
    else:
        linhas.append("✅ **Fila de IA:** todas as 6 métricas dentro da meta!")

    linhas.append(
        f"🏛️ **Esteira & DORA (7d):** {dora.get('deployment_frequency', 0)} deploys · CFR {dora.get('change_fail_rate_pct', 0)}% · Lead Time {dora.get('change_lead_time_s', 0)}s"
    )

    alertas_guard = [a for a in agentes if float(a.get("nota_slos_pct") or 100) < 100.0]
    if alertas_guard:
        linhas.append("🛡️ **Guardiões com metas em atenção:** " + " · ".join(f"{a['icone']} {a['nome']} ({a['nota_slos_pct']}%)" for a in alertas_guard))

    semis_err = [s for s in semis if int((s.get("saude") or {}).get("erros_ativos") or 0) > 0]
    if semis_err:
        linhas.append("⚔️ **Semideuses com erros ativos:** " + " · ".join(f"{s['icone']} {s['nome']} ({s['app']}: {s['saude']['erros_ativos']} erro(s))" for s in semis_err))
    else:
        linhas.append("⚔️ **Semideuses:** todos os projetos sem alertas críticos recentes.")

    linhas.append(
        f"📋 **Delegações N2 pendentes:** {len(dels_pend)} "
        f"(launchd 08:00 {'ativo ✅' if n2_off.get('launchd_carregado') else 'pendente ⚠️'})"
    )
    ints_soc = socrates.listar_interrogatorios(limit=20)
    ciclos_soc = int(db.kv_get("socrates_ciclos") or 0)
    linhas.append(f"🗣️ **Sócrates (Ciclo #{ciclos_soc}):** {len(ints_soc)} questionário(s) recente(s) cobrando o Olimpo → N1 → N2")
    try:
        saude_iris = iris.coletar_saude()
        av_iris = iris.slos_agente(saude_iris)
        ordem_i = ", ".join(saude_iris.get("fila_ordem") or []) or "vazia"
        linhas.append(
            f"🌈 **Íris (Muse · Prioridade Total):** {saude_iris.get('cards_ativos', 0)} ativo(s) · "
            f"Zeus OK {saude_iris.get('confirmados_zeus', 0)} · SLA 1 ciclo {saude_iris.get('cobertura_sla_pct', 100.0)}% · "
            f"SLOs {av_iris.get('nota_slos_pct', 100.0)}% · topo: {ordem_i}"
        )
    except Exception:
        saude_iris = {}
        av_iris = {}

    return {
        "timestamp": time.time(),
        "resumo_texto": "\n".join(linhas),
        "resumo_global": rg,
        "memoria": mem,
        "fila": fila,
        "slos_fila": slos_fila,
        "dora_7d": dora,
        "arsenal": armas,
        "socrates_ciclos": ciclos_soc,
        "interrogatorios_socrates": ints_soc,
        "iris": {"saude": saude_iris, "nota_slos_pct": av_iris.get("nota_slos_pct")},
        "agentes": [
            {
                "id": a["id"], "nome": a["nome"], "icone": a["icone"], "n2_nome": a["n2_nome"],
                "etapa": a["etapa"], "nota_slos_pct": a["nota_slos_pct"], "resumo_curto": a["resumo_curto"],
                "arma": (a.get("arma_atual") or {}).get("nome"), "modelo": (a.get("arma_atual") or {}).get("modelo"),
            }
            for a in agentes
        ],
        "semideuses": [
            {
                "app": s["app"], "nome": s["nome"], "icone": s["icone"], "jira_epic": s["jira_epic"],
                "erros_ativos": (s.get("saude") or {}).get("erros_ativos", 0),
                "nota_slos_pct": s.get("nota_slos_pct", 100.0),
            }
            for s in semis
        ],
        "delegacoes_pendentes": dels_pend[:15],
    }


def historico(limit: int = 30) -> list[dict[str, Any]]:
    rows = db.query("SELECT * FROM olimpo_conversas ORDER BY id DESC LIMIT ?", (limit,))
    return list(reversed(rows))


def limpar_chat() -> dict[str, Any]:
    db.execute("DELETE FROM olimpo_conversas")
    audit.record("olimpo", "limpar_chat", status="ok")
    return {"ok": True}


def _detectar_app(msg_low: str) -> str | None:
    for app, aliases in _ALIASES_APPS.items():
        if any(re.search(rf"\b{re.escape(al)}\b", msg_low) for al in aliases):
            return app
    return None


def _classificar_pedido_rapido(mensagem: str) -> dict[str, Any] | None:
    """Roteador determinístico rápido para comandos diretos — funciona mesmo se a fila de IA estiver ocupada."""
    low = (mensagem or "").strip().lower()
    if not low:
        return {"acao": "relatorio", "alvo": "olimpo", "motivo": "pedido vazio -> status geral"}
    quem_pede = zeus_pedido.agente_do_texto(low)
    if quem_pede:
        return {"acao": "prioridade_zeus", "alvo": quem_pede, "motivo": "pedido de prioridade ao Zeus"}

    # 1. Pedido de status geral / o que está acontecendo
    if any(k in low for k in ("o que está acontecendo", "o que esta acontecendo", "status geral", "como está tudo", "como esta tudo", "resumo", "panorama", "relatório", "relatorio")):
        if not any(k in low for k in ("criar card", "feature", "corrigir", "liberar ram", "limpar disco", "rodar")):
            return {"acao": "relatorio", "alvo": "olimpo", "motivo": "consulta de panorama ao vivo"}

    # 2. Pedido direcionado a um Semideus (projeto específico)
    app = _detectar_app(low)
    if app:
        if any(k in low for k in ("erro", "erros", "quebrou", "falha", "diagnosticar", "tratar", "travou", "consertar")):
            return {"acao": "diagnosticar_semideus", "alvo": app, "motivo": f"diagnóstico/autocura do Semideus de {app}"}
        if any(k in low for k in ("card", "milagre", "feature", "melhoria", "criar", "adicionar", "implementar", "quero um", "preciso de")):
            return {"acao": "semideus_chat", "alvo": app, "motivo": f"pedido de evolução encaminhado ao Semideus de {app}"}

    # 3. Comandos diretos para os 15 Guardiões
    regras_guardioes = (
        ("iris", ("íris", "iris", "muse", "prioridade-total", "prioridade total", "kan-2397")),
        ("socrates", ("sócrates", "socrates", "platão", "platao", "interrogar", "cobrar métricas", "cobrar metricas", "cobrar kpis", "moscardo")),
        ("cerbero", ("cérbero", "cerbero", "memória", "memoria", "ram", "swap", "zumbi", "fila de ia", "destravar fila", "liberar ram")),
        ("prometeu", ("prometeu", "modelo", "modelos", "arma", "armas", "arsenal", "calibrar", "quarentena", "titular", "arena", "garimpo")),
        ("odisseu", ("odisseu", "jira", "auditar card", "cards mal escritos")),
        ("atlas", ("atlas", "esteira", "sdlc", "dora")),
        ("demeter", ("deméter", "demeter", "perséfone", "persefone", "banco", "bancos", "postgres", "postgresql", "tabela", "tabelas", "chave estrangeira", "órfão", "orfaos", "diagrama do banco", "dba")),
        ("hestia", ("héstia", "hestia", "disco", "ssd", "backup", "limpar disco")),
        ("egide", ("égide", "egide", "segurança", "seguranca", "sbom", "porta pública", "portas", "bandit", "segredo")),
        ("hermes", ("hermes", "whatsapp", "outbox", "webhook")),
        ("argos", ("argos", "apps paradas", "status das apps", "checar apps", "pulso das apps")),
        ("mnemosine", ("mnemosine", "catálogo", "catalogo", "openmetadata", "sincronizar", "metadados")),
        ("jano", ("jano", "porteiro", "promover", "qa antes")),
        ("caronte", ("caronte", "moeda", "quem pediu")),
        ("nemesis", ("nêmesis", "nemesis", "auditoria", "expurgar", "acessos negados")),
        ("arquimedes", ("arquimedes", "euclides", "arquitetura", "pilares", "validar arquitetura", "nota da arquitetura")),
    )
    for gid, palavras in regras_guardioes:
        if any(p in low for p in palavras):
            return {"acao": "rodar_guardiao", "alvo": gid, "motivo": f"comando mapeado para o guardião {gid}"}

    # 4. Pedido explícito de delegação N2
    if any(k in low for k in ("delegar", "delega para n2", "manda pro n2", "enviar para n2")):
        return {"acao": "delegar_n2", "alvo": "olimpo:operador", "motivo": "delegação explícita solicitada pelo operador"}

    return None


def _decidir_com_llm(mensagem: str, snap: dict[str, Any], pedir=None) -> tuple[dict[str, Any], str | None, str | None]:
    """Quando o pedido é aberto/complexo, consulta a LLM local pela fila (P1) para escolher o agente certo."""
    prompt = (
        "Você é 👑 Olimpo, o Agente Master do Gateway do Felipe. Seu papel é entender o pedido do operador "
        "e decidir qual agente acionar.\n\n"
        "GUARDIÕES DISPONÍVEIS (acao='rodar_guardiao'):\n"
        "- cerbero (fila de IA, RAM 16GB, swap, zumbis)\n"
        "- odisseu (cards no Jira, qualidade SDD)\n"
        "- atlas (esteira SDLC, DORA, erros de execução)\n"
        "- prometeu (modelos locais / armas LLM, benchmarks, quarentena)\n"
        "- hestia (SSD, disco, PostgreSQL, backups)\n"
        "- egide (segurança DevSecOps, portas, SBOM)\n"
        "- hermes (WhatsApp outbox, webhooks)\n"
        "- argos (disponibilidade e pulso das apps)\n"
        "- mnemosine (catálogo OpenMetadata, FKs)\n"
        "- jano (porteiro da prod: QA antes da main)\n"
        "- caronte (travessia dos erros: quem pediu e o que pediu)\n"
        "- nemesis (auditoria, erros 24h, retenção)\n"
        "- arquimedes (mapa da arquitetura, validação % dos 8 pilares, N2 offline)\n"
        "- demeter (bancos PostgreSQL, chaves primárias, FKs, órfãos, diagramas ER e backups)\n"
        "- socrates (questionador incansável de todos os KPIs, cadeia Sócrates -> Olimpo -> N1 -> N2)\n"
        "- iris (mensageira externa Muse, cards `iris/prioridade-total`, KAN-2397)\n\n"
        "SEMIDEUSES DOS PROJETOS (acao='semideus_chat' para criar ideia/card, ou 'diagnosticar_semideus' para erros):\n"
        "- falador (Orfeu), investigador (Perseu), pilulas (Pégaso), obsidian-graph (Dédalo), gateway (Quíron), mac-mini (Talos: memória, swap, disco e paradas do Mac)\n\n"
        "OUTRAS AÇÕES: 'relatorio' (só responder status) ou 'delegar_n2' (tarefa arquitetural para N2).\n\n"
        f"ESTADO ATUAL:\n{snap['resumo_texto']}\n\n"
        f"PEDIDO DO FELIPE:\n{mensagem}\n\n"
        'Responda APENAS JSON válido: {"acao": "relatorio|rodar_guardiao|diagnosticar_semideus|semideus_chat|delegar_n2", '
        '"alvo": "id_guardiao_ou_app", "resposta_curta": "explicação amigável em PT-BR"}'
    )
    chamar = pedir or panteao.pedir_llm
    res = chamar(CATEGORIA, prompt, "Olimpo roteamento", prioridade=PRIORIDADE, timeout=120)
    if not res.get("ok"):
        return {"acao": "relatorio", "alvo": "olimpo", "resposta_curta": ""}, res.get("model"), res.get("task_id")
    parsed = atlas._extrair_json(str(res.get("response") or ""))
    if not isinstance(parsed, dict) or not parsed.get("acao"):
        return {"acao": "relatorio", "alvo": "olimpo", "resposta_curta": str(res.get("response") or "")[:600]}, res.get("model"), res.get("task_id")
    return parsed, res.get("model"), res.get("task_id")


def executar_pedido(
    mensagem: str,
    *,
    canal: str = "painel",
    pedir=None,
    usar_llm: bool = True,
) -> dict[str, Any]:
    """Entende o pedido do Felipe (via OpenBot ou painel), aciona o agente correto e devolve resposta clara."""
    msg = (mensagem or "").strip()
    if not msg:
        raise ValueError("mensagem vazia")

    agora = time.time()
    db.execute(
        "INSERT INTO olimpo_conversas(canal, papel, conteudo, acao_executada, destino, modelo, task_id, criado_em) "
        "VALUES(?, 'user', ?, NULL, NULL, NULL, NULL, ?)",
        (canal[:20], msg, agora),
    )

    snap = resumo_executivo()
    decisao = _classificar_pedido_rapido(msg)
    modelo = None
    task_id = None
    if decisao is None and usar_llm:
        decisao, modelo, task_id = _decidir_com_llm(msg, snap, pedir=pedir)
    if decisao is None:
        decisao = {"acao": "relatorio", "alvo": "olimpo", "motivo": "fallback panorama"}

    acao = str(decisao.get("acao") or "relatorio")
    alvo = str(decisao.get("alvo") or "olimpo")
    resultado_exec: dict[str, Any] = {}
    resposta = ""

    if acao == "rodar_guardiao" and alvo in _GUARDIOES_MOD:
        mod = _GUARDIOES_MOD[alvo]
        meta = iris.META_IRIS if alvo == "iris" else panteao.PANTEAO[alvo]
        if alvo == "cerbero" and any(k in msg.lower() for k in ("ram", "memória", "memoria", "swap")):
            resultado_exec = cerbero.rodar_ciclo(forcar_ram=True)
        else:
            resultado_exec = mod.rodar_ciclo()
        n_ac = len(resultado_exec.get("acoes") or [])
        arma = arsenal.descrever_arma(atlas.modelo_preferido())
        resposta = (
            f"{meta['icone']} **{meta['nome']}** acionado pelo 👑 Olimpo (arma titular: {arma['icone']} {arma['nome']} · `{arma['modelo']}`)!\n"
            f"- Resultado: {'OK' if resultado_exec.get('ok', True) else resultado_exec.get('motivo', 'ocupado')} · {n_ac} ação(ões) executada(s)."
        )
        if resultado_exec.get("acoes"):
            resposta += "\n" + "\n".join(f"  • [{a.get('status')}] {a.get('acao_tomada')}" for a in resultado_exec["acoes"][:5])
        if alvo == "prometeu" and resultado_exec.get("calibracao"):
            cal = resultado_exec["calibracao"]
            resposta += f"\n- 🔥 Arma titular escolhida: `{cal.get('novo')}` ({cal.get('motivo')})"

    elif acao == "diagnosticar_semideus" and alvo in odisseu._apps_com_sdlc():
        info_s = semideuses.info_semideus(alvo)
        resultado_exec = semideuses.diagnosticar_e_tratar(alvo, usar_llm=False, publicar_no_chat=True)
        resposta = (
            f"{info_s['icone']} **{info_s['nome']} ({alvo})** acionado para diagnosticar e tratar erros!\n"
            f"- Status: **{resultado_exec.get('status')}** · Erros ativos: {(resultado_exec.get('saude') or {}).get('erros_ativos', 0)}\n"
            f"- Tentativas N1: {', '.join(resultado_exec.get('tentativas_n1') or ['nenhuma necessária'])}\n"
            f"- Delegações N2 geradas: {len(resultado_exec.get('delegacoes') or [])}"
        )

    elif acao == "semideus_chat" and alvo in odisseu._apps_com_sdlc():
        info_s = semideuses.info_semideus(alvo)
        resultado_exec = semideuses.conversar(alvo, msg, pedir=pedir)
        modelo = resultado_exec.get("modelo") or modelo
        task_id = resultado_exec.get("task_id") or task_id
        resposta = f"{info_s['icone']} **Encaminhado para {info_s['nome']} ({alvo}):**\n{resultado_exec.get('resposta', '')}"
        if resultado_exec.get("rascunho"):
            r = resultado_exec["rascunho"]
            resposta += f"\n\n📜 Rascunho de Milagre pronto: **{r['titulo']}** (🧭 Odisseu {r['nota_odisseu']}/100) — abra `⚔️ Semideuses` ou o chat da app para confirmar no Jira!"

    elif acao == "prioridade_zeus":
        resultado_exec = zeus_haiku.pedir(alvo, msg, de_novo=True)
        if resultado_exec["aprova"]:
            ate = time.strftime("%d/%m %H:%M", time.localtime(resultado_exec["ate"]))
            resposta = f"⚡ **Zeus** deu prioridade máxima na fila a `{alvo}` até {ate}. Motivo: {resultado_exec['porque']}"
        else:
            resposta = f"⚡ **Zeus** não deu prioridade a `{alvo}`. Motivo: {resultado_exec['porque']} {zeus_haiku.MUDE}"

    elif acao == "delegar_n2":
        d = atlas.criar_delegacao(
            alvo=alvo[:100] or "olimpo:pedido",
            titulo=f"[Olimpo] {msg[:140]}",
            acao_pedida=msg,
            contexto=snap["resumo_texto"][:1400],
            prioridade="alta",
            origem="olimpo",
        )
        resultado_exec = d
        resposta = f"📋 **Delegado ao N2** pelo 👑 Olimpo (`{d['delegacao_id']}`, status `{d['status']}`). Será atendido na rotina diária das 08:00."

    else:
        acao = "relatorio"
        alvo = "olimpo"
        extra = str(decisao.get("resposta_curta") or "").strip()
        resposta = (f"{extra}\n\n" if extra else "") + snap["resumo_texto"]

    if modelo:
        db.garantir_modelo(modelo)
    db.execute(
        "INSERT INTO olimpo_conversas(canal, papel, conteudo, acao_executada, destino, modelo, task_id, criado_em) "
        "VALUES(?, 'assistant', ?, ?, ?, ?, ?, ?)",
        (canal[:20], resposta, acao, alvo, modelo, task_id, time.time()),
    )
    audit.record("olimpo", acao, target=alvo[:100], kind=canal, status="ok")
    return {
        "ok": True,
        "acao": acao,
        "destino": alvo,
        "resposta": resposta,
        "resultado": resultado_exec,
        "modelo": modelo,
        "arma": arsenal.descrever_arma(modelo or atlas.modelo_preferido()),
        "historico": historico(limit=25),
    }


_ARQUIVO_GUARDIAO = {
    "cerbero": "gateway/cerbero.py, gateway/ai_queue.py",
    "odisseu": "gateway/odisseu.py",
    "atlas": "gateway/atlas.py",                 # o motor da esteira mora no repo sdlc
    "hestia": "gateway/hestia.py, gateway/disco.py",
    "egide": "gateway/egide.py",
    "hermes": "gateway/hermes.py, gateway/whatsapp.py",
    "prometeu": "gateway/prometeu.py, gateway/arena_prometeu.py",
    "argos": "gateway/argos.py, gateway/procs.py",
    "mnemosine": "gateway/mnemosine.py, gateway/catalog.py",
    "nemesis": "gateway/nemesis.py, gateway/audit.py",
    "jano": "gateway/jano_guardiao.py",
    "caronte": "gateway/caronte.py",
    "arquimedes": "gateway/arquimedes.py",
    "demeter": "gateway/demeter.py, gateway/dba.py, gateway/backup.py",
    "iris": "gateway/iris.py, gateway/iris_metricas.py",
}
_KV_SOCRATES_CARDS = "socrates_cards_esteira"
# 0 = sem teto artificial diário (cada KPI já é deduplicado por kpi_id em _KV_SOCRATES_CARDS)
_MAX_CARDS_DIA = int(os.environ.get("OLIMPO_MAX_CARDS_DIA", "0"))
# KPIs puramente de hardware/disco/esquema externo que um diff de código no Gateway não corrige
_KPIS_INFRA_DIRETO_N2 = {
    "hestia:ssd_livre_gb",
    "hestia:ssd_uso_pct",
    "hestia:pg_total_mb",
    "cerbero:margem_memoria_16gb",
    "demeter:tabelas_sem_pk",
    "demeter:colunas_sem_fk",
}
_TESTE_FOCADO_GUARDIAO = {
    "cerbero": ".venv/bin/python -m pytest -q tests/test_cerbero.py tests/test_olimpo_arsenal.py",
    "odisseu": ".venv/bin/python -m pytest -q tests/test_odisseu.py",
    "atlas": ".venv/bin/python -m pytest -q tests/test_atlas.py",
    "prometeu": ".venv/bin/python -m pytest -q tests/test_olimpo_arsenal.py tests/test_panteao.py",
    "demeter": ".venv/bin/python -m pytest -q tests/test_panteao.py",
    "egide": ".venv/bin/python -m pytest -q tests/test_panteao.py",
    "nemesis": ".venv/bin/python -m pytest -q tests/test_panteao.py",
    "jano": ".venv/bin/python -m pytest -q tests/test_jano_guardiao.py",
    "caronte": ".venv/bin/python -m pytest -q tests/test_caronte.py",
    "hermes": ".venv/bin/python -m pytest -q tests/test_panteao.py",
    "argos": ".venv/bin/python -m pytest -q tests/test_panteao.py",
    "mnemosine": ".venv/bin/python -m pytest -q tests/test_panteao.py",
    "arquimedes": ".venv/bin/python -m pytest -q tests/test_panteao.py",
    "hestia": ".venv/bin/python -m pytest -q tests/test_panteao.py tests/test_olimpo_arsenal.py",
    "iris": ".venv/bin/python -m pytest -q tests/test_iris.py",
}


def _montar_spec_sdd_kpi(app_alvo: str, kpi: dict[str, Any], arquivos: str, acao_n1: str) -> tuple[str, str]:
    apps = odisseu._apps_com_sdlc()
    manifest = apps.get(app_alvo) or {}
    alvo_ag = str(kpi.get("alvo_agente") or "")
    testes = (
        _TESTE_FOCADO_GUARDIAO.get(alvo_ag)
        if app_alvo == "gateway" and alvo_ag in _TESTE_FOCADO_GUARDIAO
        else str((manifest.get("sdlc") or {}).get("testes") or ".venv/bin/python -m pytest -q")
    )
    kpi_nome = str(kpi.get("kpi_nome") or kpi.get("kpi_id") or "KPI")
    valor = str(kpi.get("valor") or "-")
    meta = str(kpi.get("meta") or "-")
    det = str(kpi.get("detalhe") or "")
    titulo = f"Corrigir KPI {kpi_nome[:70]} ({valor} vs {meta})"
    desc = (
        f"Pedido: Ajustar o código para trazer o KPI '{kpi_nome}' para dentro da meta ({meta}; atual: {valor}).\n"
        f"Spec: card\n"
        f"Nível: 2\n"
        f"Arquivos: {arquivos}\n"
        f"Aceite: {testes}\n\n"
        f"O QUE:\n"
        f"- KPI fora da meta detectado por Sócrates → Olimpo: {kpi_nome} = {valor} (meta {meta}).\n"
        f"- Detalhe atual: {det or 'ver telemetria do guardião'}.\n"
        f"- Autocura N1 já tentada sem sucesso: {acao_n1}.\n\n"
        f"ASSINATURA:\n"
        f"Manter contratos e endpoints existentes retrocompatíveis.\n\n"
        f"EXEMPLOS:\n"
        f"- Após a correção, o indicador '{kpi_nome}' deve atender à meta '{meta}' sem quebrar os testes existentes.\n\n"
        f"CASOS-LIMITE:\n"
        f"- Não gerar loop infinito, não estourar RAM de 16 GB e não apagar dados reais.\n\n"
        f"PASSOS:\n"
        f"1. Identificar nos arquivos listados a causa que mantém '{kpi_nome}' fora da meta.\n"
        f"2. Aplicar a menor mudança cirúrgica necessária para corrigir o comportamento.\n"
        f"3. Adicionar ou atualizar teste unitário provando a correção e rodar `{testes}`.\n\n"
        f"NÃO FAÇA:\n"
        f"- Não alterar arquivos fora do campo Arquivos\n"
        f"- Não chamar LLM fora da fila oficial do Gateway\n"
    )
    return titulo[:120], desc


def _tentar_card_esteira(
    kpi: dict[str, Any],
    alvo: str,
    app_alvo: str,
    acao_n1: str,
    *,
    jira=None,
) -> tuple[str, str | None, str]:
    """Degrau 2 obrigatório: antes de delegar ao N2, N1 cria card SDD no Jira e manda para a Esteira SDLC."""
    now = time.time()
    kpi_id = str(kpi.get("kpi_id") or alvo)
    # app mac-mini (Talos): swap, memória e travamento são do Mac, não se corrigem com card de código
    if (kpi_id in _KPIS_INFRA_DIRETO_N2 and jira is None) or app_alvo == "mac-mini":
        return "infra_direto_n2", None, f"KPI de infraestrutura/dados ({kpi_id}) não se resolve com PR no código do Gateway → escalando direto ao N2"
    reg = db.kv_get(_KV_SOCRATES_CARDS) or {}
    if not isinstance(reg, dict):
        reg = {}

    # 1. Já existe card aberto/registrado para este KPI? Checa o status real na Esteira!
    prev = reg.get(kpi_id)
    if isinstance(prev, dict) and prev.get("card_key"):
        ck = str(prev["card_key"])
        try:
            semideuses.sincronizar_status_milagres()
        except Exception:
            pass
        row = db.one("SELECT status FROM semideuses_milagres WHERE card_key = ?", (ck,))
        st = str((row or {}).get("status") or "enviado_jira")
        idade_h = (now - float(prev.get("criado_em") or now)) / 3600.0
        if st in ("enviado_jira", "em_esteira") and idade_h < 24.0:
            return "aguardando_esteira", ck, f"Card {ck} já está na Esteira SDLC (status={st}) — aguardando resultado antes de acionar N2"
        if st == "falhou" or idade_h >= 24.0:
            return "esteira_falhou", ck, f"Card {ck} na Esteira falhou/expirou (status={st}) → liberado para escalar ao N2"
        if st == "concluido":
            return "esteira_reincidiu", ck, f"Card {ck} foi concluído na Esteira mas KPI continuou fora da meta → escalando ao N2"

    # 2. Não existe card ainda: cria card SDD no Jira (respeitando teto diário para não poluir o Jira)
    apps_sdlc = odisseu._apps_com_sdlc()
    if app_alvo not in apps_sdlc:
        return "sem_esteira", None, f"App '{app_alvo}' sem esteira SDLC configurada"

    dia = int(now // 86400)
    hoje_cnt = sum(1 for v in reg.values() if isinstance(v, dict) and int(float(v.get("criado_em") or 0) // 86400) == dia)
    if _MAX_CARDS_DIA > 0 and hoje_cnt >= _MAX_CARDS_DIA and jira is None:
        return "limite_cards_dia", None, f"Limite diário de {_MAX_CARDS_DIA} cards automáticos SDD atingido hoje — escalando ao N2"

    arquivos = (_ARQUIVO_GUARDIAO.get(alvo) or "gateway/main.py").split(",")[0]     # card = 1 arquivo principal
    if app_alvo != "gateway":
        pasta = Path(os.path.expanduser(str((apps_sdlc[app_alvo].get("sdlc") or {}).get("pasta") or "")))
        metrica = {"nome": kpi.get("kpi_nome"), "o_que_e": kpi.get("detalhe")}
        citados = [a for a in semideuses._arquivos_para_metrica(pasta, metrica) if a in f"{kpi.get('kpi_nome')} {kpi.get('detalhe')}"]
        if not citados:      # arquivo adivinhado pelo nome do KPI vira card que ninguém consegue fazer (KAN-3076)
            return "sem_arquivo", None, "O KPI não aponta o arquivo com defeito: precisa de diagnóstico, não de card de código"
        arquivos = citados[0]

    tit, desc = _montar_spec_sdd_kpi(app_alvo, kpi, arquivos, acao_n1)
    try:
        mil = semideuses.pedir_milagre(app_alvo, tit, desc, jira=jira)
        ck = str(mil["card_key"])
        reg[kpi_id] = {"card_key": ck, "app": app_alvo, "criado_em": now}
        db.kv_set(_KV_SOCRATES_CARDS, reg)
        return "criou_card", ck, f"Card {ck} criado no Jira (Odisseu {mil.get('nota_odisseu', 0)}/100) e enviado à Esteira SDLC"
    except Exception as e:
        return "erro_jira", None, f"Não foi possível criar card na Esteira ({str(e)[:120]}) → escalando ao N2"


def responder_socrates(kpi: dict[str, Any], pergunta: str, *, jira=None) -> dict[str, Any]:
    """Cadeia Socrática (4 degraus): Sócrates → Olimpo → N1 autocura → Card na Esteira → Só se falhar, N1 cobra N2!"""
    alvo = str(kpi.get("alvo_agente") or "")
    app = kpi.get("app")
    kpi_nome = str(kpi.get("kpi_nome") or kpi.get("kpi_id") or "kpi")
    valor = str(kpi.get("valor") or "")
    meta = str(kpi.get("meta") or "")

    # Caso 1: Sócrates cobrou a própria fila do Conselho N2
    if alvo == "conselho_n2":
        n2_st = arquimedes.status_n2_offline()
        pend = int(n2_st.get("delegacoes_pendentes") or 0)
        resp_ol = f"👑 Olimpo cobrou o Conselho N2: {pend} delegação(ões) pendente(s); LaunchAgent={'ativo ✅' if n2_st.get('launchd_carregado') else 'inativo ⚠️'}."
        cobr_n2 = f"Conselho N2 cobrado pelo Olimpo ({pend} pendências; próxima janela 08:00 ou botão Chamar N2 agora)."
        audit.record("olimpo", "cobranca_socrates_n2", target="conselho_n2", status="ok")
        return {
            "resposta_olimpo": resp_ol,
            "acao_n1": "Status do LaunchAgent com.flose.panteao-n2 verificado",
            "cobranca_n2": cobr_n2,
            "delegacao_id": None,
            "status": "cobrado_n2" if pend > 10 else "resolvido_n1",
        }

    # Caso 1B: Sócrates questionou o 🔥 Prometeu sobre modelos disponíveis, notas baixas ou histórico antigo
    kpi_id_str = str(kpi.get("kpi_id") or "")
    if alvo == "prometeu" and kpi_id_str.startswith(("prometeu:modelo_", "prometeu:arma_")):
        return prometeu.responder_socrates_modelo(kpi, pergunta)

    # Caso 2: KPI pertence a um Semideus (projeto local)
    if alvo == "semideus" and app:
        info_s = semideuses.info_semideus(app)
        resp_ol = f"👑 Olimpo recebeu a cobrança de Sócrates e acionou {info_s['icone']} {info_s['nome']} ({app}) agora."
        res_s = semideuses.diagnosticar_e_tratar(app, usar_llm=False, publicar_no_chat=False)
        tents = ", ".join(res_s.get("tentativas_n1") or ["verificação de saúde"])
        if res_s.get("status") in ("saudavel", "autocura", "tratado_esteira") and not (res_s.get("delegacoes") or []):
            return {
                "resposta_olimpo": resp_ol,
                "acao_n1": f"{info_s['nome']} executou N1: {tents[:200]} (status={res_s.get('status')})",
                "cobranca_n2": "",
                "delegacao_id": None,
                "status": "resolvido_n1",
            }
        # Degrau 2: antes de delegar ao N2, envia card SDD para a Esteira local da app!
        est_cod, ck, est_msg = _tentar_card_esteira(kpi, alvo, app, tents, jira=jira)
        if est_cod in ("criou_card", "aguardando_esteira"):
            return {
                "resposta_olimpo": resp_ol,
                "acao_n1": f"{info_s['nome']} tentou N1 ({tents[:120]}) → {est_msg}",
                "cobranca_n2": f"⏳ Aguardando Esteira SDLC ({ck}) — só escala ao N2 se falhar",
                "delegacao_id": None,
                "card_key": ck,
                "status": "em_esteira",
            }
        # Degrau 3: Esteira falhou/reincidiu -> agora SIM delega ao N2!
        dels = res_s.get("delegacoes") or []
        did = dels[0]["delegacao_id"] if dels else None
        if not did:
            d = atlas.criar_delegacao(
                alvo=f"semideus:{app}:{kpi.get('kpi_id')}",
                titulo=f"[Cobrança Socrática · {info_s['nome']}] {kpi_nome} em {valor} (meta {meta})",
                acao_pedida=f"N1 tentou ({tents}) e Esteira ({est_msg}). Corrigir causa raiz de {kpi_nome} ({valor} vs {meta}).",
                contexto=pergunta[:600],
                prioridade="alta",
                app=app,
                origem="semideus",
            )
            did = d["delegacao_id"]
        return {
            "resposta_olimpo": resp_ol,
            "acao_n1": f"{info_s['nome']} tentou N1 + Esteira ({est_msg})",
            "cobranca_n2": f"{info_s['nome']} cobrou o Conselho N2 (delegação {did})",
            "delegacao_id": did,
            "card_key": ck,
            "status": "cobrado_n2",
        }

    # Caso 3: KPI pertence a um dos Guardiões N1 (ou 🌈 Íris)
    mod = _GUARDIOES_MOD.get(alvo)
    meta_g = iris.META_IRIS if alvo == "iris" else (panteao.PANTEAO.get(alvo) or {"nome": alvo, "icone": "⚡", "n2_nome": "N2", "n2_icone": "⚖️"})
    resp_ol = f"👑 Olimpo recebeu o questionamento de Sócrates e cobrou {meta_g['icone']} {meta_g['nome']} para ajustar '{kpi_nome}'."

    # Degrau 1: Autocura N1
    acao_n1 = "guardião não possui ciclo executável"
    melhorou = False
    if mod and hasattr(mod, "rodar_ciclo"):
        try:
            r_n1 = mod.rodar_ciclo()
            n_ac = len(r_n1.get("acoes") or [])
            acao_n1 = f"{meta_g['nome']} rodou autocura N1 ({n_ac} ação(ões))"
            slos_pos = r_n1.get("slos")
            if slos_pos is None and hasattr(mod, "slos_agente"):
                slos_pos = (mod.slos_agente() or {}).get("slos") or []
            slo_alvo_id = str(kpi.get("kpi_id") or "").split(":", 1)[-1]
            achou = next((s for s in (slos_pos or []) if s.get("id") == slo_alvo_id), None)
            if achou and achou.get("ok"):
                melhorou = True
                acao_n1 += f" → KPI ajustado para {achou.get('valor')}{achou.get('unidade', '')} ✅"
        except Exception as e:
            acao_n1 = f"{meta_g['nome']} falhou na autocura N1: {str(e)[:120]}"

    if melhorou:
        audit.record("olimpo", "cobranca_socrates_resolvida", target=alvo, status="ok")
        return {
            "resposta_olimpo": resp_ol,
            "acao_n1": acao_n1,
            "cobranca_n2": "",
            "delegacao_id": None,
            "status": "resolvido_n1",
        }

    # Degrau 2: N1 cria Card SDD e manda para a Esteira SDLC antes de acionar N2!
    est_cod, ck, est_msg = _tentar_card_esteira(kpi, alvo, "gateway", acao_n1, jira=jira)
    if est_cod in ("criou_card", "aguardando_esteira"):
        audit.record("olimpo", "cobranca_socrates_esteira", target=alvo, kind=ck, status="ok")
        return {
            "resposta_olimpo": resp_ol,
            "acao_n1": f"{acao_n1} → {est_msg}",
            "cobranca_n2": f"⏳ Aguardando Esteira SDLC ({ck}) — só escala a {meta_g['n2_icone']} {meta_g['n2_nome']} se falhar",
            "delegacao_id": None,
            "card_key": ck,
            "status": "em_esteira",
        }

    # Degrau 3: Esteira falhou / reincidiu / indisponível -> agora SIM o N1 cobra seu Parceiro N2!
    d = atlas.criar_delegacao(
        alvo=f"{alvo}:socrates:{kpi.get('kpi_id')}",
        titulo=f"[Cobrança Socrática · {meta_g['nome']}] {kpi_nome} em {valor} (meta {meta})",
        acao_pedida=(
            f"Cadeia Sócrates → Olimpo → {meta_g['nome']}: (1) Autocura N1: {acao_n1}. "
            f"(2) Esteira SDLC: {est_msg}. O KPI '{kpi_nome}' continuou em {valor} (meta {meta}). "
            f"{meta_g['nome']} agora cobra {meta_g['n2_icone']} {meta_g['n2_nome']} (N2) para corrigir a causa raiz."
        ),
        contexto=pergunta[:800],
        prioridade="alta" if kpi.get("veredito_obj") == "RUIM" else "media",
        arquivos_sugeridos=_ARQUIVO_GUARDIAO.get(alvo, "gateway/main.py"),
        origem=alvo if alvo in panteao.PANTEAO else "olimpo",
    )
    did = d["delegacao_id"]
    cobr_n2 = f"{meta_g['icone']} {meta_g['nome']} cobrou {meta_g['n2_icone']} {meta_g['n2_nome']} (N2 · {did})" + (f" após {ck}" if ck else "") + (" [reforço]" if d.get("duplicada") else "")
    audit.record("olimpo", "cobranca_socrates_n2", target=alvo, kind=did, status="ok")
    return {
        "resposta_olimpo": resp_ol,
        "acao_n1": f"{acao_n1} · {est_msg}",
        "cobranca_n2": cobr_n2,
        "delegacao_id": did,
        "card_key": ck,
        "status": "cobrado_n2",
    }


# ---------------------------------------------------------------- 💪 pauta do Hércules
# Felipe, 18/12/2026: "quem escolhe a ordem das tarefas do Hércules é o Olimpo". Regra em código (a LLM só explica,
# como na Fila negociadora): peso do erro × lei do projeto × cobrança do Sócrates × erro ainda vivo.
LEI_FILA = {"ai_queue", "cerbero", "prometeu", "ai", "nemesis"}
LEI_ESTEIRA = {"atlas", "sdlc"}
LEI_ROTEIRO = {"orfeu", "agente_roteirista", "falador"}
VIVO_S = 6 * 3600


def _lei(f: dict[str, Any]) -> tuple[float, str]:
    quem = {str(f.get("origem") or ""), str(f.get("agente") or "")}
    if quem & LEI_FILA:
        return 2.0, "lei: a fila primeiro"
    if quem & LEI_ESTEIRA:
        return 2.0, "lei: a esteira primeiro"
    if quem & LEI_ROTEIRO:
        return 2.0, "lei: o roteiro primeiro"
    return 1.0, ""


def _peso_zeus(f: dict[str, Any], agora: float) -> tuple[float, str]:
    """Prioridade explícita que o Zeus deu ao agente (pedido vigente em zeus_pedidos)."""
    ag = str(f.get("agente") or "")
    if not ag:
        return 1.0, ""
    try:
        from . import zeus_pedido
        if zeus_pedido.vigente(ag, agora=agora):
            return 2.5, "⚡ Zeus deu prioridade"
    except Exception:
        pass
    return 1.0, ""


def pauta_hercules(familias: list[dict[str, Any]], agora: float | None = None) -> list[dict[str, Any]]:
    """Ordena as famílias de erro do Tártaro para o Hércules. Cada uma ganha `ordem` (pontos do Olimpo/Zeus) e `motivo`."""
    agora = agora or time.time()
    cobra: dict[str, int] = {}
    try:
        for r in db.query("SELECT alvo_agente a, COUNT(*) n FROM socrates_interrogatorios WHERE criado_em>? "
                          "AND veredito<>'OK' AND status NOT LIKE 'resolvido%' GROUP BY alvo_agente", (agora - 86400,)):
            cobra[str(r["a"] or "")] = int(r["n"] or 0)
    except Exception:
        pass
    out = []
    for f in familias:
        lei, por_lei = _lei(f)
        peso_z, por_zeus = _peso_zeus(f, agora)
        n_soc = cobra.get(str(f.get("agente") or ""), 0)
        soc = 1.0 + min(1.0, n_soc / 200.0)                        # até o dobro para o agente mais cobrado
        ult = float(f.get("ultima") or 0)
        vivo = 1.5 if ult and agora - ult < VIVO_S else 0.5 if ult else 1.0
        motivos = [m for m in (por_zeus, por_lei, f"Sócrates cobrou {n_soc}× em 24 h" if n_soc else "",
                               "ainda acontecendo (6 h)" if vivo > 1 else "parado há mais de 6 h" if vivo < 1 else "") if m]
        out.append({**f, "ordem": round(float(f.get("pontos") or 0) * lei * peso_z * soc * vivo, 1),
                    "motivo": " · ".join(motivos) or "só o peso do erro"})
    return sorted(out, key=lambda x: -x["ordem"])
