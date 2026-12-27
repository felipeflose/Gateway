"""Semideuses — Assistentes interativos de cada projeto local que transformam ideias em Milagres (cards SDD no Jira).

Na mitologia do Panteão do Gateway:
- Os 7 Guardiões N1 e seus 7 Parceiros N2 governam o Olimpo da infraestrutura e da esteira SDLC.
- Os projetos reais do Mac do Felipe (Falador, Investigador, Pílulas/Instagram, Obsidian Graph e o próprio Gateway)
  são os **Semideuses**: filhos heróis que vivem no mundo mortal do código e levam suas preces (cards SDD)
  ao altar do Jira, onde Odisseu os audita, a Esteira os executa, Atlas os sustenta e Cérbero guarda a fila.

Leis respeitadas:
- Toda chamada de IA passa pela fila oficial do Gateway (`panteao.pedir_llm`, categoria `semideus`, prioridade P1).
- Todo estado fica no PostgreSQL (`semideuses_chat`, `semideuses_milagres`, com FKs para `apps` e `modelos`).
- Todo rascunho de card passa pelo auditor determinístico do Odisseu (`odisseu.auditar_card`) antes de ir ao Jira.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
import time
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from . import ai_queue, atlas, audit, cerbero, db, odisseu, odisseu_fatias, panteao, sdlc_agente

log = logging.getLogger("gateway.semideuses")

CATEGORIA = "semideus"
PRIORIDADE = int(os.environ.get("SEMIDEUS_PRIORIDADE", "1"))  # P1: interativo no chat sem atropelar P0 (Atlas/Cérbero)
INTERVALO_VIGIA = int(os.environ.get("SEMIDEUS_INTERVALO", "600"))
JIRA_BASE = os.environ.get("GATEWAY_JIRA_URL", "https://feelipflose.atlassian.net").rstrip("/")
_DB_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,60}$")
_worker: threading.Thread | None = None
_vigia_lock = threading.Lock()

ORDEM_SEMIDEUSES = ("falador", "investigador", "pilulas", "obsidian-graph", "gateway", "mac-mini")

SEMIDEUSES: dict[str, dict[str, Any]] = {
    "falador": {
        "app": "falador",
        "nome": "Orfeu",
        "icone": "🎵",
        "cor": "#ec4899",
        "epiteto": "O Bardo da Voz e dos Vídeos",
        "filiacao": "Filho de Apolo e da musa Calíope",
        "dominio": "Roteiros por LLM, Voz Neural, Lip-Sync, Copa de Modelos e Remotion",
        "historia": (
            "Na mitologia grega, Orfeu encantava deuses, mortais e até as pedras com a música de sua lira e sua voz. "
            "No ecossistema do Felipe, Orfeu representa o Falador: transforma documentos frios em vídeos narrados "
            "com voz, legenda sincronizada na fala e animações no Remotion, entregando tudo no WhatsApp e Telegram."
        ),
        "visual_animacao": (
            "Lira luminosa rosa-dourada emitindo ondas sonoras que viram cenas de vídeo e legendas flutuantes; "
            "quando pede um milagre, uma nota dourada sobe da lira até a bússola de Odisseu no Jira."
        ),
        "exemplos_prece": [
            "Quero um teste novo garantindo que a legenda nunca ultrapassa 2 linhas por tela",
            "Preciso de um endpoint no Falador para consultar o status do último short renderizado",
            "Quero registrar no banco o tempo de geração do áudio de cada vídeo",
        ],
    },
    "investigador": {
        "app": "investigador",
        "nome": "Perseu",
        "icone": "🔭",
        "cor": "#6366f1",
        "epiteto": "O Explorador de Fontes e Evidências",
        "filiacao": "Filho de Zeus e Dânae",
        "dominio": "Pesquisa Estruturada, Coleta de Fontes, Cruzamento e Síntese",
        "historia": (
            "Herói filho de Zeus que usou o escudo polido como espelho para enxergar o que ninguém ousava olhar "
            "diretamente. Perseu encarna o Investigador: percorre fontes, filtra ruído e traz sínteses verificadas "
            "sem cair em alucinações ou becos sem saída."
        ),
        "visual_animacao": (
            "Luneta índigo e escudo espelhado refletindo feixes de evidências e fontes conectadas; "
            "quando pede um milagre, um pergaminho selado voa do escudo espelhado rumo ao Olimpo."
        ),
        "exemplos_prece": [
            "Quero adicionar filtro por data na busca de fontes do Investigador",
            "Preciso salvar o resumo das fontes coletadas em tabela com chave estrangeira",
            "Quero um teste cobrindo falha de timeout ao consultar uma fonte externa",
        ],
    },
    "pilulas": {
        "app": "pilulas",
        "nome": "Pégaso",
        "icone": "🪽",
        "cor": "#f43f5e",
        "epiteto": "O Mensageiro Alado do Instagram",
        "filiacao": "Nascido de Poseidon e das águas inspiradoras do Hélicon",
        "dominio": "Pílulas de Conteúdo, Roteiros Curtos, Grade Editorial e Publicação",
        "historia": (
            "Corcel alado imortal que nasceu junto às fontes das Musas no Monte Hélicon e levava inspiração pelos "
            "céus com velocidade incomparável. Pégaso representa o projeto Pílulas/Instagram: transforma insights "
            "técnicos em doses curtas, visuais e ritmadas que voam direto para o feed e reels."
        ),
        "visual_animacao": (
            "Asas carmim brilhantes espalhando cápsulas luminosas de conteúdo em órbita rápida; "
            "quando pede um milagre, Pégaso dispara uma centelha alada até a mesa de cartas de Odisseu."
        ),
        "exemplos_prece": [
            "Quero validar o limite de caracteres da legenda antes de agendar uma pílula",
            "Preciso gerar variações de gancho (hook) para os primeiros 3 segundos do reel",
            "Quero um relatório simples das pílulas publicadas na última semana",
        ],
    },
    "obsidian-graph": {
        "app": "obsidian-graph",
        "nome": "Dédalo",
        "icone": "🕸️",
        "cor": "#14b8a6",
        "epiteto": "O Arquiteto do Labirinto de Notas",
        "filiacao": "Descendente de Hefesto e da linhagem real de Atenas",
        "dominio": "Grafo de Conhecimento, Conexões Obsidian, Busca Semântica e Navegação",
        "historia": (
            "Mestre artesão e inventor grego que construiu o Labirinto de Creta e as asas para sobrevoá-lo. "
            "Dédalo governa o Obsidian Graph: conecta centenas de notas soltas em um mapa navegável onde cada "
            "fio de Ariadne revela relações escondidas no conhecimento do Felipe."
        ),
        "visual_animacao": (
            "Teia geométrica turquesa em 3D com nós de notas pulsando como estrelas dentro de um labirinto de luz; "
            "quando pede um milagre, um fio dourado sobe do grafo até o altar do Jira."
        ),
        "exemplos_prece": [
            "Quero destacar visualmente no grafo as notas órfãs sem nenhuma ligação",
            "Preciso de um filtro por tag no endpoint de busca do grafo",
            "Quero teste automatizado para garantir que links quebrados não derrubam o parser",
        ],
    },
    "gateway": {
        "app": "gateway",
        "nome": "Quíron",
        "icone": "🏹",
        "cor": "#eab308",
        "epiteto": "O Mestre Sábio dos Heróis",
        "filiacao": "Filho de Cronos e da oceânide Filira",
        "dominio": "Plataforma Gateway, Fila de IA, WhatsApp, Catálogo, Esteira e Panteão",
        "historia": (
            "O mais sábio e justo dos centauros, mentor de Aquiles, Jasão e Asclépio. Enquanto os outros heróis "
            "cumprem missões específicas, Quíron treina e conecta todos eles — exatamente como o Gateway coordena "
            "a fila única de IA, o PostgreSQL, o WhatsApp e a própria esteira SDLC no Mac Mini de 16 GB."
        ),
        "visual_animacao": (
            "Arco dourado e mapa estelar ligando todos os projetos ao templo central do Gateway; "
            "quando pede um milagre, uma flecha de luz dourada acende um novo card na esteira."
        ),
        "exemplos_prece": [
            "Quero um endpoint de resumo semanal consolidando métricas do Panteão",
            "Preciso adicionar filtro por período na tela de auditoria do painel",
            "Quero um teste garantindo que apps removidas não aparecem na lista ativa",
        ],
    },
    "mac-mini": {
        "app": "mac-mini",
        "nome": "Talos",
        "icone": "🗿",
        "cor": "#b45309",
        "epiteto": "O Gigante de Bronze que Nunca Dorme",
        "filiacao": "Forjado por Hefesto a pedido de Zeus para guardar Creta",
        "dominio": "Mac mini: memória, swap, disco, energia, paradas e o freio da fila",
        "historia": (
            "Gigante de bronze que dava três voltas por dia em torno de Creta para que nada a derrubasse. Talos guarda o "
            "Mac mini de 16 GB: mede a memória a cada 10 segundos, freia a fila antes do travamento, não deixa o Mac "
            "dormir e escreve o motivo e o efeito de cada decisão. O Claude é o conselheiro dele."
        ),
        "visual_animacao": (
            "Gigante de bronze caminhando em volta de uma ilha com o Mac mini no centro, veias de luz subindo e descendo "
            "conforme a memória; quando freia a fila, ele finca o pé e a luz se acalma."
        ),
        "exemplos_prece": [
            "Quero saber por que o swap subiu hoje de madrugada",
            "Preciso de um aviso no WhatsApp quando o disco cair mais de 5 GB em um dia",
            "Quero um teste para a regra que freia a fila quando o swap sobe rápido",
        ],
    },
}


def info_semideus(app: str) -> dict[str, Any]:
    """Retorna metadados mitológicos do Semideus da app (com fallback limpo para apps futuras)."""
    if app in SEMIDEUSES:
        return dict(SEMIDEUSES[app])
    nome_cap = app.replace("-", " ").replace("_", " ").title()
    return {
        "app": app,
        "nome": f"Herói de {nome_cap}",
        "icone": "⚔️",
        "cor": "#94a3b8",
        "epiteto": f"Semideus do projeto {nome_cap}",
        "filiacao": "Descendente do Panteão do Gateway",
        "dominio": f"Evolução contínua e cards SDD do projeto {app}",
        "historia": (
            f"Semideus ligado ao projeto {app}, encarregado de ouvir as ideias do Felipe, "
            "ler o código real do repositório e transformar desejos em cards SDD prontos para a esteira."
        ),
        "visual_animacao": (
            f"Espada prateada com o emblema de {app} erguida em direção ao Olimpo para enviar preces ao Jira."
        ),
        "exemplos_prece": [
            f"Quero criar um teste novo para um módulo principal de {app}",
            f"Preciso de uma pequena melhoria documentada no repositório de {app}",
        ],
    }


def _url_jira(card_key: str) -> str:
    return f"{JIRA_BASE}/browse/{card_key}"


def _contexto_projeto(app: str, manifest: dict[str, Any], mensagem: str) -> dict[str, Any]:
    sdlc_cfg = manifest.get("sdlc") or {}
    pasta_str = os.path.expanduser(str(sdlc_cfg.get("pasta") or ""))
    pasta = Path(pasta_str) if pasta_str else None
    epico = str(manifest.get("jira_epic") or "")
    testes = str(sdlc_cfg.get("testes") or "pytest -q")

    arquivos = "(pasta do repositório não encontrada)"
    resumo_doc = ""
    if pasta and pasta.is_dir():
        arquivos = odisseu._contexto_repo(pasta, mensagem, "", limite=25)
        for doc_nome in ("AGENTS.md", "README.md"):
            doc_path = pasta / doc_nome
            if doc_path.is_file():
                try:
                    resumo_doc = doc_path.read_text(encoding="utf-8", errors="ignore")[:1200].strip()
                    if resumo_doc:
                        resumo_doc = f"[{doc_nome}]\n{resumo_doc}"
                        break
                except OSError:
                    pass

    saude = db.kv_get(f"semideus_saude_{app}") or inspecionar_saude_app(app)
    resumo_saude = str((saude or {}).get("resumo_texto") or "")

    return {
        "app": app,
        "epico": epico,
        "pasta": pasta_str,
        "testes": testes,
        "arquivos": arquivos,
        "resumo_doc": resumo_doc,
        "resumo_saude": resumo_saude,
    }


def _auditar_rascunho(app: str, manifest: dict[str, Any], titulo: str, descricao: str) -> dict[str, Any]:
    """Audita o rascunho no mesmo portão determinístico do Odisseu antes de ir ao Jira."""
    epico = str(manifest.get("jira_epic") or "")
    fake_issue = {
        "key": "RASCUNHO",
        "fields": {
            "summary": titulo.strip(),
            "labels": [app, "sdlc", "pronto-para-ia"],
            "parent": {"key": epico} if epico else {},
            "description": descricao.strip(),
        },
    }
    aud = odisseu.auditar_card(fake_issue)
    return {
        "titulo": titulo.strip(),
        "descricao": descricao.strip(),
        "nota_odisseu": int(aud["nota"]),
        "pronto_odisseu": bool(aud["pronto"]),
        "problemas": list(aud["problemas"]),
    }


def _montar_prompt(
    info: dict[str, Any],
    ctx: dict[str, Any],
    historico: list[dict[str, Any]],
    mensagem: str,
) -> str:
    hist_txt = "\n".join(
        f"{'Felipe' if m['papel'] == 'user' else info['nome']}: {m['conteudo'][:500]}"
        for m in historico[-6:]
    ) or "(início da conversa)"

    return (
        f"Você é {info['nome']} ({info['epiteto']}), o Semideus assistente do projeto '{ctx['app']}'.\n"
        f"Domínio: {info['dominio']}.\n"
        f"Sua missão: conversar em Português do Brasil (frases curtas, claras, sem jargão desnecessário) "
        f"com o Felipe para transformar ideias — mesmo vagas — em um card SDD cirúrgico ('Milagre') "
        f"que passe de primeira na auditoria do Odisseu (nota >= 80) e na esteira SDLC.\n\n"
        f"CONTEXTO REAL DO PROJETO '{ctx['app']}':\n"
        f"- Épico Jira: {ctx['epico'] or '(não configurado)'}\n"
        f"- Comando de teste padrão: {ctx['testes']}\n"
        f"- Arquivos reais do repositório (use SOMENTE caminhos desta lista ou marque '(novo)' para arquivo novo):\n"
        f"{ctx['arquivos']}\n\n"
        + (f"RESUMO DO PROJETO:\n{ctx['resumo_doc']}\n\n" if ctx["resumo_doc"] else "")
        + (f"SAÚDE E ERROS RECENTES AO VIVO:\n{ctx['resumo_saude']}\n\n" if ctx.get("resumo_saude") else "")
        + f"HISTÓRICO RECENTE DO CHAT:\n{hist_txt}\n\n"
        f"NOVA MENSAGEM DO FELIPE:\n{mensagem}\n\n"
        "REGRAS PARA O CARD SDD:\n"
        "1. Se a ideia do Felipe ainda estiver muito vaga (não dá para saber o comportamento esperado), "
        "faça 1 ou 2 perguntas diretas e coloque pronto_para_card=false.\n"
        "2. Se já der para propor uma primeira versão concreta e pequena (1 arquivo principal real + o teste dele), "
        "preencha pronto_para_card=true com o card completo NO MOLDE EXATO abaixo:\n"
        "Pedido: <1 frase direta>\n"
        "Spec: card\n"
        "Nível: 1\n"
        "Arquivos: <1 arquivo principal real e o teste dele, separados por vírgula; use '(novo)' se for arquivo novo>\n"
        f"Aceite: {ctx['testes']}\n\n"
        "O QUE:\n<objetivo claro>\n\n"
        "ASSINATURA:\n<funções, rotas ou estruturas envolvidas>\n\n"
        "EXEMPLOS:\n<entrada -> saída esperada>\n\n"
        "CASOS-LIMITE:\n<erros ou bordas a tratar>\n\n"
        "PASSOS:\n1. <passo objetivo>\n2. <teste verificável>\n\n"
        "NÃO FAÇA:\n- Não alterar arquivos fora do campo Arquivos\n- Não chamar LLM fora da fila do Gateway\n\n"
        "Responda EXCLUSIVAMENTE em JSON válido (sem markdown fora do JSON):\n"
        '{"resposta": "sua resposta amigável em PT-BR explicando o plano ou tirando dúvida", '
        '"pronto_para_card": true, '
        '"card": {"titulo": "título curto do card", "descricao": "texto completo no molde acima"}}'
    )


def historico_chat(app: str, limit: int = 30) -> list[dict[str, Any]]:
    rows = db.query(
        "SELECT id, app, semideus, papel, conteudo, rascunho_json, modelo, task_id, criado_em "
        "FROM semideuses_chat WHERE app = ? ORDER BY id DESC LIMIT ?",
        (app, max(limit * 3, 60)),
    )
    out: list[dict[str, Any]] = []
    for r in reversed(rows):
        rasc = None
        if r.get("rascunho_json"):
            try:
                rasc = json.loads(r["rascunho_json"])
            except Exception:
                rasc = None
        conteudo = str(r.get("conteudo") or "")
        # Colapsa relatórios automáticos idênticos consecutivos para não poluir o chat
        if (
            out
            and r["papel"] == "assistant"
            and out[-1]["papel"] == "assistant"
            and conteudo.startswith("🩺")
            and out[-1]["conteudo"] == conteudo
        ):
            out[-1]["criado_em"] = r["criado_em"]
            out[-1]["repeticoes"] = int(out[-1].get("repeticoes") or 1) + 1
            continue
        out.append({
            "id": r["id"],
            "app": r["app"],
            "semideus": r["semideus"],
            "papel": r["papel"],
            "conteudo": conteudo,
            "rascunho": rasc,
            "modelo": r.get("modelo"),
            "task_id": r.get("task_id"),
            "criado_em": r["criado_em"],
        })
    return out[-limit:]


def limpar_chat(app: str) -> dict[str, Any]:
    apps = odisseu._apps_com_sdlc()
    if app not in apps:
        raise ValueError(f"app '{app}' não encontrada ou sem bloco sdlc")
    db.execute("DELETE FROM semideuses_chat WHERE app = ?", (app,))
    audit.record("semideus", "limpar_chat", app=app, target=info_semideus(app)["nome"], status="ok")
    return {"ok": True, "app": app}


def conversar(app: str, mensagem: str, *, pedir=None) -> dict[str, Any]:
    """Envia mensagem ao Semideus da app usando LLM local pela fila de IA (P1) e pré-audita rascunho no Odisseu."""
    msg = (mensagem or "").strip()
    if not msg:
        raise ValueError("mensagem vazia")

    apps = odisseu._apps_com_sdlc()
    if app not in apps:
        raise ValueError(f"app '{app}' não encontrada ou sem bloco sdlc")
    manifest = apps[app]
    info = info_semideus(app)
    agora = time.time()

    hist_anterior = historico_chat(app, limit=10)
    db.execute(
        "INSERT INTO semideuses_chat(app, semideus, papel, conteudo, rascunho_json, modelo, task_id, criado_em) "
        "VALUES(?, ?, 'user', ?, NULL, NULL, NULL, ?)",
        (app, info["nome"], msg, agora),
    )

    # Atalho instantâneo: se o operador perguntar sobre maturidade / 100 métricas
    low = msg.lower()
    pede_mat = (
        pedir is None
        and any(k in low for k in ("maturidade", "100 metricas", "100 métricas", "nivel de maturidade", "nível de maturidade"))
        and not any(k in low for k in ("criar card", "novo card", "milagre"))
    )
    if pede_mat:
        from . import maturidade_semideuses
        mat = maturidade_semideuses.obter_maturidade_completa(app, forcar=False)
        nv = mat.get("nivel") or {}
        pior = mat.get("pior_dimensao") or {}
        linhas = [
            f"🏆 **Maturidade de {info['icone']} {info['nome']} ({app}):** "
            f"**Nível {mat['nivel_int']}/5 — {nv.get('nome', '')}** ({mat['nivel_float']}/5.00 · {mat['nota_pct']}% · {mat['metricas_ok']}/100 métricas OK)",
        ]
        if nv.get("proximo_nivel") is not None:
            linhas.append(f"🎯 Faltam **{nv['falta_pct']}%** para atingir o **Nível {nv['proximo_nivel']} ({nv['proximo_nome']})**.")
        if pior:
            linhas.append(f"📉 **Dimensão mais fraca:** {pior.get('icone', '')} {pior.get('id', '')} {pior.get('nome', '')} ({pior.get('nota_pct', 0)}%, {pior.get('ok', 0)}/10 OK).")
        alavs = (mat.get("alavancas") or [])[:4]
        if alavs:
            linhas.append("🚀 **Top alavancas para subir de nível:**")
            for al in alavs:
                linhas.append(f"- `{al['codigo']}` **{al['nome']}** (atual: {al['valor']} · meta: {al['meta']}) → {al['como_subir']}")
        texto_mat = "\n".join(linhas)
        db.execute(
            "INSERT INTO semideuses_chat(app, semideus, papel, conteudo, rascunho_json, modelo, task_id, criado_em) "
            "VALUES(?, ?, 'assistant', ?, NULL, NULL, NULL, ?)",
            (app, info["nome"], texto_mat, time.time()),
        )
        audit.record("semideus", "chat_maturidade", app=app, target=info["nome"], kind=f"nivel_{mat['nivel_int']}", status="ok")
        return {
            "ok": True,
            "app": app,
            "semideus": info["nome"],
            "resposta": texto_mat,
            "rascunho": None,
            "modelo": None,
            "task_id": None,
            "historico": historico_chat(app),
        }

    # Atalho instantâneo: se o operador perguntar sobre erros, status ou pedir para tratar erros agora
    pede_diag = (
        pedir is None
        and any(k in low for k in ("erro", "erros", "status", "o que está acontecendo", "o que esta acontecendo", "o que você está fazendo", "o que voce esta fazendo", "trata", "tratar", "corrigir", "diagnóstico", "diagnostico", "saúde", "saude"))
        and not any(k in low for k in ("criar card", "novo card", "milagre", "quero adicionar", "quero uma tela", "nova funcionalidade"))
    )
    if pede_diag:
        diag = diagnosticar_e_tratar(app, usar_llm=False, publicar_no_chat=False)
        sd = diag.get("saude") or {}
        achs = sd.get("achados") or []
        dels_app = [d for d in atlas.listar_delegacoes(limit=10, origem="semideus") if d.get("app") == app and d.get("status") in ("pendente", "em_andamento")]
        mils_app = listar_milagres(app=app, limit=5)
        linhas = [f"🩺 **Relatório ao vivo de {info['icone']} {info['nome']} ({app})** — status: **{sd.get('status', 'ok')}**"]
        if achs:
            linhas.append(f"⚠️ **Erros ativos ({len(achs)}):**")
            for a in achs:
                linhas.append(f"- [{a['severidade'].upper()}] {a['titulo']} — {str(a.get('detalhe') or '')[:180]}")
            if diag.get("tentativas_n1"):
                linhas.append("🔧 **Autocura N1 executada agora:** " + " · ".join(diag["tentativas_n1"]))
        else:
            linhas.append("✅ Nenhum erro crítico ativo encontrado agora!")
        if mils_app:
            linhas.append("✨ **Cards na Esteira SDLC:** " + ", ".join(f"{m['card_key']} ({m['status']})" for m in mils_app[:4]))
        if dels_app:
            linhas.append("📋 **Delegações abertas no Conselho N2 (08:00 / botão Chamar N2):** " + ", ".join(f"{d['delegacao_id']} ({d['titulo'][:55]})" for d in dels_app[:4]))
        texto_diag = "\n".join(linhas)
        rasc_diag = diag.get("rascunho") if achs else None
        db.execute(
            "INSERT INTO semideuses_chat(app, semideus, papel, conteudo, rascunho_json, modelo, task_id, criado_em) "
            "VALUES(?, ?, 'assistant', ?, ?, NULL, NULL, ?)",
            (app, info["nome"], texto_diag, json.dumps(rasc_diag, ensure_ascii=False) if rasc_diag else None, time.time()),
        )
        audit.record("semideus", "chat_diagnostico", app=app, target=info["nome"], kind=diag.get("status"), status="ok")
        return {
            "ok": True,
            "app": app,
            "semideus": info["nome"],
            "resposta": texto_diag,
            "rascunho": rasc_diag,
            "modelo": None,
            "task_id": None,
            "historico": historico_chat(app),
        }

    ctx = _contexto_projeto(app, manifest, msg)
    prompt = _montar_prompt(info, ctx, hist_anterior, msg)

    chamar = pedir or panteao.pedir_llm
    res = chamar(
        CATEGORIA,
        prompt,
        f"{info['nome']} ({app})",
        prioridade=PRIORIDADE,
        timeout=300,
    )

    modelo = res.get("model") or atlas.modelo_preferido()
    task_id = res.get("task_id")

    if not res.get("ok"):
        erro = str(res.get("error") or "falha na fila de IA")[:240]
        texto_resp = f"Não consegui consultar o modelo local pela fila agora ({erro}). Tente novamente em instantes."
        if modelo:
            db.garantir_modelo(modelo)
        db.execute(
            "INSERT INTO semideuses_chat(app, semideus, papel, conteudo, rascunho_json, modelo, task_id, criado_em) "
            "VALUES(?, ?, 'assistant', ?, NULL, ?, ?, ?)",
            (app, info["nome"], texto_resp, modelo, task_id, time.time()),
        )
        audit.record("semideus", "chat_erro", app=app, target=info["nome"], error=erro, status="erro")
        return {
            "ok": False,
            "error": erro,
            "app": app,
            "semideus": info["nome"],
            "resposta": texto_resp,
            "rascunho": None,
            "modelo": modelo,
            "task_id": task_id,
            "historico": historico_chat(app),
        }

    bruto = str(res.get("response") or "").strip()
    parsed = atlas._extrair_json(bruto)
    resposta = str(parsed.get("resposta") or "").strip() if isinstance(parsed, dict) else ""
    if not resposta:
        resposta = bruto[:1800] or "Entendi! Me diga um pouco mais sobre o resultado esperado."

    rascunho = None
    if isinstance(parsed, dict) and parsed.get("pronto_para_card") and isinstance(parsed.get("card"), dict):
        card = parsed["card"]
        tit = str(card.get("titulo") or "").strip()
        desc = str(card.get("descricao") or "").strip()
        if tit and desc:
            rascunho = _auditar_rascunho(app, manifest, tit, desc)

    if modelo:
        db.garantir_modelo(modelo)
    db.execute(
        "INSERT INTO semideuses_chat(app, semideus, papel, conteudo, rascunho_json, modelo, task_id, criado_em) "
        "VALUES(?, ?, 'assistant', ?, ?, ?, ?, ?)",
        (
            app,
            info["nome"],
            resposta,
            json.dumps(rascunho, ensure_ascii=False) if rascunho else None,
            modelo,
            task_id,
            time.time(),
        ),
    )
    audit.record(
        "semideus",
        "chat",
        app=app,
        target=info["nome"],
        kind="rascunho" if rascunho else "conversa",
        status="ok",
    )
    return {
        "ok": True,
        "app": app,
        "semideus": info["nome"],
        "resposta": resposta,
        "rascunho": rascunho,
        "modelo": modelo,
        "task_id": task_id,
        "historico": historico_chat(app),
    }


def pedir_milagre(app: str, titulo: str, descricao: str, *, jira=None) -> dict[str, Any]:
    """Cria o card real no Jira sob o épico do projeto com labels `[app, 'sdlc', 'pronto-para-ia']`."""
    tit = (titulo or "").strip()
    desc = (descricao or "").strip()
    if not tit or not desc:
        raise ValueError("título e descrição são obrigatórios para pedir um milagre")

    apps = odisseu._apps_com_sdlc()
    if app not in apps:
        raise ValueError(f"app '{app}' não encontrada ou sem bloco sdlc")
    manifest = apps[app]
    epico = str(manifest.get("jira_epic") or "").strip()
    if not epico:
        raise ValueError(f"app '{app}' não possui 'jira_epic' configurado no manifesto")

    info = info_semideus(app)
    aud = _auditar_rascunho(app, manifest, tit, desc)

    j = jira or sdlc_agente._jira()
    labels = odisseu_fatias.labels_na_porta(app, tit, desc, [app, "sdlc", "pronto-para-ia"])
    card_key = j.criar(epico, tit, desc, labels)

    agora = time.time()
    milagre_id = uuid.uuid4().hex[:12]
    db.execute(
        "INSERT INTO semideuses_milagres("
        "milagre_id, app, semideus, card_key, titulo, descricao, nota_odisseu, status, criado_em, atualizado_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, 'enviado_jira', ?, ?)",
        (milagre_id, app, info["nome"], card_key, tit[:200], desc, aud["nota_odisseu"], agora, agora),
    )

    msg_conf = (
        f"✨ Milagre enviado ao Jira como **{card_key}** (épico {epico})!\n"
        f"Nota prévia do Odisseu: {aud['nota_odisseu']}/100. "
        "Agora Odisseu, a Esteira SDLC e Atlas assumem o caminho até a entrega."
    )
    db.execute(
        "INSERT INTO semideuses_chat(app, semideus, papel, conteudo, rascunho_json, modelo, task_id, criado_em) "
        "VALUES(?, ?, 'assistant', ?, NULL, NULL, NULL, ?)",
        (app, info["nome"], msg_conf, agora),
    )
    audit.record("semideus", "milagre_criado", app=app, target=card_key, kind="jira", status="ok")

    return {
        "ok": True,
        "milagre_id": milagre_id,
        "card_key": card_key,
        "url_jira": _url_jira(card_key),
        "epico": epico,
        "app": app,
        "semideus": info["nome"],
        "titulo": tit,
        "nota_odisseu": aud["nota_odisseu"],
        "pronto_odisseu": aud["pronto_odisseu"],
        "problemas": aud["problemas"],
        "status": "enviado_jira",
    }


def _arquivos_para_metrica(pasta: Path | None, metrica: dict[str, Any], extras: list[str] | None = None) -> list[str]:
    """Localiza arquivos reais do repositório citados na métrica/pedido (com fallback pelo odisseu)."""
    if not pasta or not pasta.is_dir():
        return ["README.md"]
    candidatos: list[str] = []
    for x in (extras or []):
        s = str(x or "").strip()
        if s and s not in candidatos:
            candidatos.append(s)
    texto = "\n".join(
        str(metrica.get(k) or "") for k in ("nome", "o_que_e", "como_subir")
    )
    for m in re.findall(r"`([a-zA-Z0-9_./-]+\.[a-zA-Z0-9]+)`", texto):
        if m not in candidatos:
            candidatos.append(m)
    for m in re.findall(r"\b((?:app|tests|gateway|scripts|context|docs)/[a-zA-Z0-9_./-]+)", texto):
        limpo = m.rstrip(".,;:)")
        if limpo not in candidatos:
            candidatos.append(limpo)
    if "gateway.app.json" in texto and "gateway.app.json" not in candidatos:
        candidatos.append("gateway.app.json")

    reais = [p for p in candidatos if (pasta / p).is_file()]
    if not reais:
        ctx_linhas = odisseu._contexto_repo(
            pasta, str(metrica.get("nome") or ""), str(metrica.get("como_subir") or ""), limite=3
        ).splitlines()
        for ln in ctx_linhas:
            ln = ln.strip()
            if ln and not ln.startswith("(") and (pasta / ln).is_file() and ln not in reais:
                reais.append(ln)
    if not reais:
        for fb in ("app/main.py", "app/painel.py", "README.md"):
            if (pasta / fb).is_file():
                reais.append(fb)
                break
    return reais[:3] or ["README.md"]


def _montar_rascunho_ajuste_sdd(
    app: str,
    manifest: dict[str, Any],
    *,
    titulo: str,
    objetivo: str,
    arquivos: list[str],
    detalhes: list[str],
    codigo: str = "",
) -> dict[str, Any]:
    """Monta um rascunho SDD completo auditado pelo Odisseu para envio à Esteira SDLC."""
    testes = str((manifest.get("sdlc") or {}).get("testes") or "pytest -q")
    tit = titulo.strip()
    if codigo and f"[{codigo}]" not in tit:
        tit = f"[{codigo}] {tit}"
    bullets = "\n".join(f"- {d}" for d in detalhes if str(d or "").strip()) or f"- {objetivo}"
    arqs_txt = ", ".join(arquivos[:3]) or "README.md"
    desc = (
        f"Pedido: {objetivo}\n"
        "Spec: card\n"
        "Nível: 2\n"
        f"Arquivos: {arqs_txt}\n"
        f"Aceite: {testes}\n\n"
        f"O QUE:\n{bullets}\n\n"
        "ASSINATURA:\n"
        "Manter interfaces públicas existentes e contratos atuais da aplicação; aplicar ajuste cirúrgico apenas nos arquivos listados.\n\n"
        "EXEMPLOS:\n"
        "- Entrada/estado antes do ajuste -> comportamento esperado conforme a meta verificável.\n\n"
        "CASOS-LIMITE:\n"
        "- Não quebrar rotas/testes existentes nem aumentar uso de memória além dos 16 GB do Mac.\n"
        "- Tratar valores vazios, None ou erros transitórios sem derrubar o worker/painel.\n\n"
        "PASSOS:\n"
        "1. Inspecionar os arquivos listados e implementar o ajuste necessário.\n"
        "2. Adicionar ou atualizar testes unitários cobrindo o cenário e casos-limite.\n"
        f"3. Rodar `{testes}` garantindo 100% dos testes passando.\n\n"
        "NÃO FAÇA:\n"
        "- Não alterar arquivos fora do campo Arquivos\n"
        "- Não chamar LLM fora da fila oficial do Gateway"
    )
    return _auditar_rascunho(app, manifest, tit[:180], desc)


def delegar_ajustes_esteira(
    app: str,
    *,
    codigos: list[str] | None = None,
    limite: int = 10,
    simular: bool = False,
    ajuste_livre: dict[str, Any] | None = None,
    jira=None,
) -> dict[str, Any]:
    """Cria (ou simula) cards SDD no Jira para a Esteira resolver métricas pendentes ou um ajuste customizado."""
    from . import maturidade_semideuses

    apps = odisseu._apps_com_sdlc()
    if app not in apps:
        raise ValueError(f"app '{app}' não encontrada ou sem bloco sdlc")
    manifest = apps[app]
    pasta_str = os.path.expanduser(str((manifest.get("sdlc") or {}).get("pasta") or ""))
    pasta = Path(pasta_str) if pasta_str else None

    ativos = db.query(
        "SELECT card_key, titulo, status FROM semideuses_milagres "
        "WHERE app = ? AND status IN ('enviado_jira', 'em_esteira') ORDER BY atualizado_em DESC",
        (app,),
    )
    criados: list[dict[str, Any]] = []
    existentes: list[dict[str, Any]] = []
    previas: list[dict[str, Any]] = []
    erros: list[dict[str, Any]] = []

    if ajuste_livre and (str(ajuste_livre.get("titulo") or "").strip() or str(ajuste_livre.get("pedido") or "").strip()):
        tit_l = str(ajuste_livre.get("titulo") or "Ajuste técnico no Investigador").strip()
        ped_l = str(ajuste_livre.get("pedido") or tit_l).strip()
        extras_l = ajuste_livre.get("arquivos")
        if isinstance(extras_l, str):
            extras_l = [x.strip() for x in extras_l.split(",") if x.strip()]
        arqs = _arquivos_para_metrica(pasta, {"nome": tit_l, "como_subir": ped_l}, extras=extras_l)
        rasc = _montar_rascunho_ajuste_sdd(
            app, manifest, titulo=tit_l, objetivo=ped_l, arquivos=arqs, detalhes=[ped_l],
        )
        if simular:
            previas.append({"codigo": "LIVRE", **rasc})
        else:
            try:
                mil = pedir_milagre(app, rasc["titulo"], rasc["descricao"], jira=jira)
                criados.append({"codigo": "LIVRE", **mil})
            except Exception as e:  # noqa: BLE001
                erros.append({"codigo": "LIVRE", "erro": str(e)[:200]})
        return {
            "ok": True, "app": app, "simular": bool(simular),
            "total_selecionados": 1, "criados": criados, "existentes": existentes,
            "previas": previas, "erros": erros,
        }

    mat = maturidade_semideuses.obter_maturidade_completa(app, forcar=False)
    metricas = list(mat.get("metricas") or [])
    if codigos:
        alvos = {str(c).strip().upper() for c in codigos if str(c).strip()}
        selecionadas = [m for m in metricas if str(m.get("codigo") or "").upper() in alvos]
    else:
        selecionadas = [m for m in metricas if m.get("status") != "ok"]
    selecionadas.sort(key=lambda m: (0 if m.get("status") == "bad" else (1 if m.get("status") == "warn" else 2), m.get("codigo", "")))
    lim = max(1, min(int(limite or 10), 30))
    selecionadas = selecionadas[:lim]

    for m in selecionadas:
        cod = str(m.get("codigo") or "").upper()
        ja = next((a for a in ativos if f"[{cod}]" in str(a.get("titulo") or "").upper()), None)
        if ja:
            existentes.append({
                "codigo": cod,
                "card_key": ja["card_key"],
                "url_jira": _url_jira(ja["card_key"]),
                "titulo": ja["titulo"],
                "status": ja["status"],
            })
            continue
        arqs = _arquivos_para_metrica(pasta, m)
        rasc = _montar_rascunho_ajuste_sdd(
            app,
            manifest,
            codigo=cod,
            titulo=str(m.get("nome") or cod),
            objetivo=f"Subir métrica {cod} ({m.get('nome')}) de '{m.get('valor')}' para a meta '{m.get('meta')}'",
            arquivos=arqs,
            detalhes=[
                f"Métrica {cod} ({m.get('dimensao')}): valor atual '{m.get('valor')}' vs meta '{m.get('meta')}'",
                f"O que é: {m.get('o_que_e')}",
                f"Como subir: {m.get('como_subir')}",
            ],
        )
        if simular:
            previas.append({"codigo": cod, **rasc})
        else:
            try:
                mil = pedir_milagre(app, rasc["titulo"], rasc["descricao"], jira=jira)
                criados.append({"codigo": cod, **mil})
            except Exception as e:  # noqa: BLE001
                erros.append({"codigo": cod, "erro": str(e)[:200]})

    if not simular and criados:
        chaves = ", ".join(c["card_key"] for c in criados)
        panteao.registrar_acao(
            agente="semideus",
            tipo="delegar_esteira_lote",
            alvo=app,
            severidade="baixa",
            detalhe=f"Cards criados para a Esteira SDLC: {chaves}",
            acao_tomada=f"Delegou {len(criados)} ajuste(s) à Esteira ({chaves})",
            app=app,
            status="tratado",
        )

    return {
        "ok": True,
        "app": app,
        "simular": bool(simular),
        "total_selecionados": len(selecionadas),
        "criados": criados,
        "existentes": existentes,
        "previas": previas,
        "erros": erros,
    }


def _sincronizar_status_milagres() -> None:
    """Atualiza o status dos milagres comparando `card_key` com `sdlc_execucoes` e `odisseu_cards`."""
    pendentes = db.query(
        "SELECT milagre_id, card_key, status, nota_odisseu FROM semideuses_milagres "
        "WHERE status IN ('enviado_jira', 'em_esteira')"
    )
    if not pendentes:
        return

    execucoes = {e.get("key"): e for e in (db.kv_get("sdlc_execucoes") or []) if isinstance(e, dict) and e.get("key")}
    od_rows = {
        r["card_key"]: r
        for r in db.query("SELECT card_key, nota_depois, status FROM odisseu_cards")
    }
    agora = time.time()

    for m in pendentes:
        key = m["card_key"]
        novo_status = m["status"]
        nova_nota = int(m.get("nota_odisseu") or 0)

        if key in od_rows:
            od = od_rows[key]
            if int(od.get("nota_depois") or 0) > nova_nota:
                nova_nota = int(od["nota_depois"])

        if key in execucoes:
            st_ex = str(execucoes[key].get("status") or "").lower()
            if st_ex == "aplicado":
                novo_status = "concluido"
            elif st_ex.startswith("falhou") or st_ex == "erro":
                novo_status = "falhou"
            elif st_ex:
                novo_status = "em_esteira"

        if novo_status != m["status"] or nova_nota != int(m.get("nota_odisseu") or 0):
            db.execute(
                "UPDATE semideuses_milagres SET status = ?, nota_odisseu = ?, atualizado_em = ? WHERE milagre_id = ?",
                (novo_status, nova_nota, agora, m["milagre_id"]),
            )


def listar_milagres(app: str | None = None, limit: int = 40) -> list[dict[str, Any]]:
    _sincronizar_status_milagres()
    if app:
        rows = db.query(
            "SELECT * FROM semideuses_milagres WHERE app = ? ORDER BY atualizado_em DESC LIMIT ?",
            (app, limit),
        )
    else:
        rows = db.query(
            "SELECT * FROM semideuses_milagres ORDER BY atualizado_em DESC LIMIT ?",
            (limit,),
        )
    return [{**r, "url_jira": _url_jira(r["card_key"])} for r in rows]


def _ler_banco_app_ro(db_name: str, agora: float) -> dict[str, Any]:
    """Lê de forma estritamente somente-leitura os jobs/erros recentes do PostgreSQL próprio da app."""
    if not db_name or not _DB_NAME_RE.match(db_name) or not db.usando_postgres():
        return {}
    try:
        import psycopg2
        conn = psycopg2.connect(dbname=db_name, connect_timeout=3)
        conn.set_session(readonly=True, autocommit=True)
    except Exception:
        return {}
    out: dict[str, Any] = {"banco": db_name, "jobs_por_status": {}, "erros_recentes": [], "jobs_transitorios": [], "jobs_travados": []}
    try:
        cur = conn.cursor()
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
        tabelas = {r[0] for r in cur.fetchall()}
        corte = agora - 86400
        if "jobs" in tabelas:
            cur.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status")
            out["jobs_por_status"] = {str(st): int(n) for st, n in cur.fetchall()}
            cur.execute(
                "SELECT job_id, status, created_at FROM jobs "
                "WHERE status NOT IN ('concluido','erro','recebido','aguardando_nova_tentativa','com_n2') AND created_at < %s "
                "ORDER BY created_at DESC LIMIT 10",
                (agora - 1200,),
            )
            out["jobs_travados"] = [{"job_id": r[0], "status": r[1], "idade_min": round((agora - float(r[2] or agora)) / 60, 1)} for r in cur.fetchall()]
        if "events" in tabelas:
            cur.execute(
                "SELECT ts, job_id, etapa, detalhe FROM events "
                "WHERE ts >= %s AND (etapa ILIKE '%%erro%%' OR etapa ILIKE '%%falh%%') "
                "ORDER BY ts DESC LIMIT 20",
                (corte,),
            )
            seen_trans: set[str] = set()
            for ts, jid, etapa, det in cur.fetchall():
                det_s = str(det or "")[:300]
                out["erros_recentes"].append({"ts": float(ts or 0), "job_id": jid, "etapa": etapa, "detalhe": det_s})
                low = det_s.lower()
                if jid and jid not in seen_trans and ("conexão recusada" in low or "connection refused" in low):
                    seen_trans.add(jid)
                    out["jobs_transitorios"].append(str(jid))
    except Exception as e:
        log.debug("Leitura RO de %s falhou: %s", db_name, e)
    finally:
        try:
            conn.close()
        except Exception:
            pass
    return out


def _fila_ia_retida() -> bool:
    """True quando a fila local de IA está pausada/retida de propósito (ex.: modo calor do Talos).
    Não chama `ai_queue.get_queue()` para não roubar o lock `fila_ia.lock` em processos auxiliares (ex.: Hércules)."""
    try:
        from . import talos_calor
        if talos_calor.ativo():
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        q = getattr(ai_queue, "_queue", None)
        if q is not None and hasattr(q, "_held") and q._held():
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def _app_parada_pelo_talos(app: str) -> bool:
    """True quando o Talos desligou de propósito os serviços da app para abrir memória a um modelo pesado."""
    try:
        from . import talos_apps
        estado = db.kv_get(talos_apps.CHAVE) or {}
        desligados = set(estado.get("labels") or ())
        if not desligados:
            return False
        labels_app = dict(talos_apps.APPS).get(app) or ()
        return any(lb in desligados for lb in labels_app)
    except Exception:  # noqa: BLE001
        return False


def inspecionar_saude_app(app: str, *, db_reader=None, agora: float | None = None) -> dict[str, Any]:
    """Inspeciona erros reais da app no Gateway (`ai_tasks`, `audit_events`, `wa_outbox`) e no banco próprio."""
    now = time.time() if agora is None else float(agora)
    if app == "mac-mini":
        from . import talos
        return talos.saude(now)
    corte = now - 86400
    apps = odisseu._apps_com_sdlc()
    manifest = apps.get(app) or {}

    ai_falhas = db.query(
        "SELECT task_id, model, category, status, duration_s, created_at, error "
        "FROM ai_tasks WHERE app = ? AND created_at >= ? AND status IN ('failed','cancelled') "
        "ORDER BY created_at DESC LIMIT 25",
        (app, corte),
    )
    ai_presas = db.query(
        "SELECT task_id, model, status, created_at, started_at "
        "FROM ai_tasks WHERE app = ? AND status IN ('queued','running') AND created_at < ? "
        "ORDER BY created_at ASC LIMIT 10",
        (app, now - 1200),
    )
    audit_erros = db.query(
        "SELECT ts, module, action, target, error FROM audit_events "
        "WHERE app = ? AND ts >= ? AND status = 'erro' ORDER BY ts DESC LIMIT 15",
        (app, corte),
    )
    wa_mortos_row = db.one("SELECT COUNT(*) AS n FROM wa_outbox WHERE app = ? AND status = 'morto'", (app,))
    wa_mortos = int((wa_mortos_row or {}).get("n") or 0)

    db_name = str((manifest.get("database") or {}).get("name") or f"{app.replace('-', '_')}_db").strip()
    leitor = db_reader or _ler_banco_app_ro
    app_db = leitor(db_name, now) if db_name else {}

    timeouts_ai = [t for t in ai_falhas if "timed out" in str(t.get("error") or "").lower() or "timeout" in str(t.get("error") or "").lower()]
    erros_app = list(app_db.get("erros_recentes") or [])
    timeouts_app = [e for e in erros_app if "timed out" in str(e.get("detalhe") or "").lower()]
    jobs_st = app_db.get("jobs_por_status") or {}
    jobs_recebido = int(jobs_st.get("recebido") or 0)
    jobs_erro = int(jobs_st.get("erro") or 0)
    jobs_travados = list(app_db.get("jobs_travados") or [])
    jobs_transitorios = list(app_db.get("jobs_transitorios") or [])

    achados: list[dict[str, Any]] = []

    # 1. Timeouts recorrentes na LLM / fila de IA
    n_timeouts = max(len(timeouts_ai), len(timeouts_app))
    if n_timeouts >= 2:
        modelos_to = sorted({str(t.get("model") or "") for t in timeouts_ai if t.get("model")})
        etapas_to = sorted({
            str(m.group(1))
            for e in timeouts_app
            for m in [re.search(r'"erro":\s*"([^"]+)"', str(e.get("detalhe") or ""))]
            if m
        })
        achados.append({
            "tipo": "timeout_llm_recorrente",
            "severidade": "alta",
            "autocura_possivel": True,
            "exige_n2": True,
            "titulo": f"{app}: {n_timeouts} timeouts na fila de IA em 24h ({', '.join(modelos_to or ['LLM'])})",
            "detalhe": (
                f"Detectados {n_timeouts} timeouts (360s) nas últimas 24h"
                + (f" nos modelos {', '.join(modelos_to)}" if modelos_to else "")
                + (f" nas etapas {', '.join(etapas_to)}" if etapas_to else "")
                + ". Em Mac de 16 GB isso ocorre quando num_ctx alto (ex.: 16384 em modelo 7B/14B) causa swap ou o cliente não faz fallback de modelo ao receber 'timed out'."
            ),
            "arquivos_sugeridos": "app/analyzer.py, app/gateway_client.py" if app == "investigador" else "",
        })

    # 2. Falhas transitórias de conexão com o Gateway (ex.: reinício) -> autocura via reprocessamento
    fila_retida = _fila_ia_retida()
    if jobs_transitorios and not fila_retida:
        achados.append({
            "tipo": "conexao_gateway_transitoria",
            "severidade": "media",
            "autocura_possivel": True,
            "exige_n2": len(jobs_transitorios) >= 4,
            "titulo": f"{app}: {len(jobs_transitorios)} job(s) falharam por conexão recusada ao Gateway",
            "detalhe": f"Jobs afetados: {', '.join(jobs_transitorios[:6])}. O cliente também deve tratar 'conexão recusada' em PT-BR no retry automático.",
            "jobs_transitorios": jobs_transitorios[:6],
            "arquivos_sugeridos": "app/analyzer.py, app/gateway_client.py" if app == "investigador" else "",
        })

    # 3. Fila acumulada / job travado na app ou tarefa presa >20 min na fila de IA
    parada_talos = _app_parada_pelo_talos(app) or fila_retida
    jobs_recebido_ef = 0 if parada_talos else jobs_recebido
    jobs_travados_ef = [] if parada_talos else jobs_travados
    ai_presas_ef = [] if parada_talos else ai_presas
    if jobs_recebido_ef >= 5 or jobs_travados_ef or ai_presas_ef:
        partes = []
        if jobs_recebido_ef:
            partes.append(f"{jobs_recebido_ef} jobs em 'recebido'")
        if jobs_travados_ef:
            partes.append(f"{len(jobs_travados_ef)} travado(s) ({jobs_travados_ef[0]['job_id']}:{jobs_travados_ef[0]['status']} há {jobs_travados_ef[0]['idade_min']} min)")
        if ai_presas_ef:
            partes.append(f"{len(ai_presas_ef)} tarefa(s) de IA presa(s) há >20 min")
        achados.append({
            "tipo": "fila_app_acumulada",
            "severidade": "alta" if (jobs_travados_ef or ai_presas_ef or jobs_recebido_ef >= 10) else "media",
            "autocura_possivel": True,
            "exige_n2": bool(jobs_travados_ef and jobs_recebido_ef >= 8),
            "titulo": f"{app}: fila represada ({', '.join(partes)})",
            "detalhe": "A fila de processamento da app está represada enquanto uma etapa lenta ou travada segura o worker.",
            "arquivos_sugeridos": "app/main.py, app/analyzer.py" if app == "investigador" else "",
        })

    # 4. Erros de ambiente / dependência (módulo ausente, SSD baixo, Drive bloqueante, WhatsApp morto)
    # aviso_drive (drive_travado) é aviso não-fatal tratado em segundo plano pelo disco/app, não bloqueia o worker
    erros_env = [
        e for e in erros_app
        if e.get("etapa") != "aviso_drive"
        and any(k in str(e.get("detalhe") or "").lower() for k in ("no module named", "ssd com", "resource deadlock", "weekly limit"))
    ]
    if erros_env or wa_mortos > 0:
        amostras = [str(e.get("detalhe") or "")[:120] for e in erros_env[:3]]
        if wa_mortos:
            amostras.append(f"{wa_mortos} mensagem(ns) mortas no wa_outbox")
        achados.append({
            "tipo": "erro_ambiente_ou_dep",
            "severidade": "alta",
            "autocura_possivel": False,
            "exige_n2": True,
            "titulo": f"{app}: erro de ambiente/dependência ({len(erros_env)} evento(s), {wa_mortos} WA morto)",
            "detalhe": " | ".join(amostras)[:500],
            "arquivos_sugeridos": "requirements.txt, gateway.app.json",
        })

    status = "ok"
    if any(a["severidade"] == "alta" for a in achados):
        status = "critico"
    elif achados:
        status = "atencao"

    resumo_linhas = [
        f"Status: {status} | AI falhas 24h: {len(ai_falhas)} (timeouts: {len(timeouts_ai)}, presas >20m: {len(ai_presas)}) | Audit erros 24h: {len(audit_erros)} | WA mortos: {wa_mortos}",
    ]
    if jobs_st:
        resumo_linhas.append(f"Banco {db_name}: jobs={jobs_st} (erro={jobs_erro}, recebido={jobs_recebido}, travados={len(jobs_travados)})")
    for a in achados:
        resumo_linhas.append(f"- [{a['severidade'].upper()}] {a['titulo']}: {a['detalhe'][:180]}")

    saude = {
        "app": app,
        "status": status,
        "erros_ativos": len(achados),
        "ai_falhas_24h": len(ai_falhas),
        "ai_timeouts_24h": len(timeouts_ai),
        "ai_presas": len(ai_presas),
        "audit_erros_24h": len(audit_erros),
        "wa_mortos": wa_mortos,
        "app_db": app_db,
        "achados": achados,
        "resumo_texto": "\n".join(resumo_linhas),
        "verificado_em": now,
    }
    db.kv_set(f"semideus_saude_{app}", saude)
    return saude


def _reprocessar_job_app(app: str, manifest: dict[str, Any], job_id: str) -> tuple[bool, str]:
    """Tenta reprocessamento seguro em loopback (`127.0.0.1:<porta>/jobs/<id>/reprocessar`) quando suportado."""
    porta = next((p.get("port") for p in (manifest.get("processes") or []) if p.get("port")), None)
    if not porta or not re.match(r"^[a-zA-Z0-9_-]{4,40}$", str(job_id)):
        return False, "sem porta HTTP ou job_id inválido"
    url = f"http://127.0.0.1:{int(porta)}/jobs/{job_id}/reprocessar"
    req = urllib.request.Request(url, data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return (200 <= r.status < 300), f"HTTP {r.status}"
    except Exception as e:
        return False, str(e)[:120]


def _montar_rascunho_correcao(app: str, manifest: dict[str, Any], achados: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Monta um rascunho de card SDD cirúrgico para os achados estruturais, já auditado pelo Odisseu."""
    estruturais = [a for a in achados if a.get("exige_n2")]
    if not estruturais:
        return None
    principal = estruturais[0]
    testes = str((manifest.get("sdlc") or {}).get("testes") or "pytest -q")
    pasta = Path(os.path.expanduser(str((manifest.get("sdlc") or {}).get("pasta") or "")))
    arqs = [x.strip() for x in str(principal.get("arquivos_sugeridos") or "").split(",") if x.strip()]
    arqs_validos = [a for a in arqs if pasta.is_dir() and (pasta / a).is_file()]
    if not arqs_validos and pasta.is_dir():
        arqs_validos = [linha.strip() for linha in odisseu._contexto_repo(pasta, principal["titulo"], principal["detalhe"], limite=2).splitlines() if linha.strip() and not linha.startswith("(")]

    tit = f"Corrigir {principal['tipo'].replace('_', ' ')} no {app}"
    desc = (
        f"Pedido: Resolver erro recorrente detectado pelo Semideus ({principal['titulo']})\n"
        "Spec: card\n"
        "Nível: 2\n"
        f"Arquivos: {', '.join(arqs_validos[:3]) or 'README.md'}\n"
        f"Aceite: {testes}\n\n"
        "O QUE:\n"
        + "\n".join(f"- {a['titulo']}: {a['detalhe']}" for a in estruturais[:3])
        + "\n\nASSINATURA:\nManter interfaces públicas existentes; ajustar timeout/fallback/contexto de forma retrocompatível.\n\n"
        "EXEMPLOS:\n- Ao receber 'timed out' ou 'conexão recusada', tentar fallback de modelo mais leve/menor num_ctx antes de falhar o job.\n\n"
        "CASOS-LIMITE:\n- Nunca travar o worker em loop infinito; respeitar teto de tentativas e memória livre no Mac de 16 GB.\n\n"
        "PASSOS:\n"
        "1. Ajustar o tratamento de erro/fallback e limites de contexto nos arquivos listados.\n"
        "2. Criar/atualizar teste unitário reproduzindo o erro e provando a correção.\n"
        f"3. Rodar `{testes}`.\n\n"
        "NÃO FAÇA:\n- Não alterar arquivos fora do campo Arquivos\n- Não chamar LLM fora da fila oficial do Gateway"
    )
    return _auditar_rascunho(app, manifest, tit, desc)


def _ler_trecho_suspeitos(manifest: dict[str, Any], achados: list[dict[str, Any]], max_chars: int = 2200) -> str:
    """Lê trechos curtos dos arquivos suspeitos do repo para a LLM local diagnosticar a causa raiz real."""
    pasta = Path(os.path.expanduser(str((manifest.get("sdlc") or {}).get("pasta") or "")))
    if not pasta.is_dir():
        return ""
    vistos: set[str] = set()
    partes: list[str] = []
    usado = 0
    for a in achados:
        for arq in str(a.get("arquivos_sugeridos") or "").split(","):
            arq = arq.strip()
            if not arq or arq in vistos:
                continue
            vistos.add(arq)
            p = pasta / arq
            if p.is_file():
                try:
                    txt = p.read_text(encoding="utf-8", errors="ignore")[:1200]
                    bloco = f"[{arq}]\n{txt}"
                    if usado + len(bloco) <= max_chars:
                        partes.append(bloco)
                        usado += len(bloco)
                except OSError:
                    pass
    return "\n\n".join(partes)


def _limpar_tarefas_presas_app(app: str, idade_s: int = 1200) -> int:
    """Autocura segura: cancela tarefas presas/zumbis (>20 min) da própria app na fila de IA.
    Com a fila pausada/retida (ex.: modo calor do Talos), as tarefas estão aguardando e não são canceladas."""
    if _fila_ia_retida():
        return 0
    corte = time.time() - idade_s
    canceladas = 0
    try:
        q = ai_queue.get_queue()
        if hasattr(q, "_lock") and hasattr(q, "_heap"):
            with q._lock:
                presas = [t for t in q._heap if t.app == app and t.status == "queued" and t.created_at < corte]
            for t in presas:
                if q.cancel(t.task_id):
                    canceladas += 1
    except Exception:
        pass
    return canceladas


def diagnosticar_e_tratar(
    app: str,
    *,
    saude_override: dict[str, Any] | None = None,
    pedir=None,
    chamar_cerbero=None,
    reprocessar_fn=None,
    jira=None,
    usar_llm: bool = True,
    auto_criar_card: bool = True,
    publicar_no_chat: bool = True,
) -> dict[str, Any]:
    """Escada real em 3 passos: (1) Ver erros → (2) Tentar corrigir sozinho (autocura / esteira local) → (3) Só delegar ao N2 se não conseguir."""
    apps = odisseu._apps_com_sdlc()
    if app not in apps:
        raise ValueError(f"app '{app}' não encontrada ou sem bloco sdlc")
    manifest = apps[app]
    info = info_semideus(app)

    saude = saude_override if saude_override is not None else inspecionar_saude_app(app)
    achados = list(saude.get("achados") or [])
    if app == "mac-mini":            # o Talos age no próprio laço de 10 s (gateway/talos.py): aqui só mostra o estado
        from . import talos
        acoes_t = [{"acao": d["acao"], "alvo": d["regra"], "resultado": d["resultado"]} for d in talos.dossie(time.time())["decisoes"][:10]]
        return {"ok": True, "app": app, "semideus": info["nome"], "status": saude["status"], "saude": saude, "tentativas_n1": [],
                "acoes": acoes_t, "delegacoes": [], "cards_criados": [], "rascunho": None}
    if not achados:
        db.kv_set(f"semideus_tentativas_{app}", {})
        return {
            "ok": True,
            "app": app,
            "semideus": info["nome"],
            "status": "saudavel",
            "saude": saude,
            "tentativas_n1": [],
            "acoes": [],
            "delegacoes": [],
            "cards_criados": [],
            "rascunho": None,
        }

    agora = time.time()
    bucket_6h = int(agora // (6 * 3600))
    hist_tent = db.kv_get(f"semideus_tentativas_{app}") or {}
    if hist_tent.get("_bucket") != bucket_6h:
        hist_tent = {"_bucket": bucket_6h}

    acoes: list[dict[str, Any]] = []
    delegacoes: list[dict[str, Any]] = []
    cards_criados: list[dict[str, Any]] = []
    tentativas_n1: list[str] = []
    nao_resolvidos: list[tuple[dict[str, Any], str]] = []

    cerbero_ok: bool | None = None
    cerbero_resumo = ""

    def _rodar_cerbero_uma_vez() -> tuple[bool, str]:
        nonlocal cerbero_ok, cerbero_resumo
        if cerbero_ok is not None:
            return cerbero_ok, cerbero_resumo
        try:
            n_canc = _limpar_tarefas_presas_app(app)
            fn_cerb = chamar_cerbero or (lambda: cerbero.rodar_ciclo(forcar_ram=True))
            rc = fn_cerb()
            n_ac = len((rc or {}).get("acoes") or [])
            cerbero_ok = bool((rc or {}).get("ok", True))
            cerbero_resumo = f"Cérbero acionado ({n_ac} ações, {n_canc} tarefa(s) presa(s) da app limpa(s))"
            tentativas_n1.append(cerbero_resumo)
            ac = panteao.registrar_acao(
                agente="semideus",
                tipo="autocura_fila_cerbero",
                alvo=f"{app}:fila_ia",
                severidade="media",
                detalhe=f"{info['nome']} tentou aliviar fila de IA e RAM antes de escalar",
                acao_tomada=cerbero_resumo,
                status="autocura",
                app=app,
            )
            acoes.append(ac)
        except Exception as e:
            cerbero_ok = False
            cerbero_resumo = f"Cérbero falhou: {str(e)[:120]}"
            tentativas_n1.append(cerbero_resumo)
        return cerbero_ok, cerbero_resumo

    # PASSO 2: TENTAR CORRIGIR CADA ACHADO SOZINHO ANTES DE DELEGAR
    for a in achados:
        tipo = a["tipo"]
        n_tent = int(hist_tent.get(tipo) or 0) + 1
        hist_tent[tipo] = n_tent

        # 2A. Erro transitório de conexão com Gateway -> tenta reprocessar os jobs primeiro
        if tipo == "conexao_gateway_transitoria":
            reproc = reprocessar_fn or _reprocessar_job_app
            jobs = list(a.get("jobs_transitorios") or [])[:3]
            reprocessados, falhas_rep = [], []
            for jid in jobs:
                ok_r, msg_r = reproc(app, manifest, jid)
                if ok_r:
                    reprocessados.append(jid)
                else:
                    falhas_rep.append(f"{jid}:{msg_r}")
            tentativas_n1.append(f"Reprocessar transitórios ({len(reprocessados)}/{len(jobs)} ok)")
            if reprocessados and n_tent == 1:
                acoes.append(panteao.registrar_acao(
                    agente="semideus",
                    tipo="reprocessar_transitorio",
                    alvo=f"{app}:{','.join(reprocessados)}",
                    severidade="media",
                    detalhe="Jobs falharam por conexão recusada transitória ao Gateway",
                    acao_tomada=f"Resolvido em N1: re-enfileirou {len(reprocessados)} job(s) ({', '.join(reprocessados)})",
                    status="autocura",
                    app=app,
                ))
                continue  # Resolvido sozinho -> NÃO delega!
            motivo = (
                f"Reincidiu na tentativa #{n_tent} após reprocessar jobs (falta retry em PT-BR para 'conexão recusada')"
                if reprocessados
                else f"Tentou reprocessar {len(jobs)} job(s) mas falhou ({', '.join(falhas_rep[:3])})"
            )
            nao_resolvidos.append((a, motivo))
            continue

        # 2B. Fila represada / tarefa presa -> tenta destravar com Cérbero + limpar tarefa presa primeiro
        if tipo == "fila_app_acumulada":
            ok_c, msg_c = _rodar_cerbero_uma_vez()
            if ok_c and n_tent == 1:
                continue  # Tentou autocura na 1ª vez -> aguarda próximo ciclo antes de delegar!
            motivo = f"Fila continuou represada mesmo após tentativa #{n_tent} ({msg_c})"
            nao_resolvidos.append((a, motivo))
            continue

        # 2C. Timeout recorrente na LLM (código/config) -> tenta Cérbero + LLM local/SDD para esteira corrigir
        if tipo == "timeout_llm_recorrente":
            _, msg_c = _rodar_cerbero_uma_vez()
            nao_resolvidos.append((a, f"Timeout recorrente de código/configuração após alívio de fila ({msg_c})"))
            continue

        # 2D. Erro de ambiente / dependência (SSD baixo -> aciona Héstia em N1 antes de delegar!)
        det_low = str(a.get("detalhe") or "").lower()
        if any(k in det_low for k in ("ssd", "espaço suficiente", "espaco suficiente", "disco")):
            try:
                from . import hestia
                rh = hestia.rodar_ciclo()
                n_h = len((rh or {}).get("acoes") or [])
                tentativas_n1.append(f"🏺 Héstia acionada para liberar SSD ({n_h} ação(ões))")
                acoes.append(panteao.registrar_acao(
                    agente="semideus", tipo="autocura_ssd_hestia", alvo=f"{app}:ssd", severidade="alta",
                    detalhe=str(a.get("detalhe") or "")[:300],
                    acao_tomada=f"Semideus acionou 🏺 Héstia para faxina de SSD ({n_h} ação(ões))",
                    status="autocura", app=app,
                ))
            except Exception as e:
                tentativas_n1.append(f"Tentou acionar Héstia: {str(e)[:80]}")
            nao_resolvidos.append((a, "SSD abaixo do mínimo exigido para baixar modelo — Héstia acionada, requer liberação adicional ou N2"))
            continue

        tentativas_n1.append(f"Verificado erro de ambiente ({tipo}): requer intervenção N2")
        nao_resolvidos.append((a, "Erro de dependência/ambiente fora do alcance de autocura N1"))

    # PASSO 2.5: PARA ERROS DE CÓDIGO NÃO RESOLVIDOS OPERACIONALMENTE, TENTA RESOLVER VIA LLM LOCAL + CARD SDD NA ESTEIRA
    analise_ia = ""
    modelo_usado = None
    task_id = None
    rascunho_ia: dict[str, Any] | None = None
    ia_pediu_n2 = False

    if nao_resolvidos and usar_llm:
        fila_livre = True
        if pedir is None:
            try:
                q = ai_queue.get_queue()
                with q._lock:
                    fila_livre = len(q._heap) < 3
            except Exception:
                fila_livre = False
        if fila_livre:
            trecho = _ler_trecho_suspeitos(manifest, [a for a, _ in nao_resolvidos])
            testes = str((manifest.get("sdlc") or {}).get("testes") or "pytest -q")
            prompt_diag = (
                f"Você é {info['nome']}, Semideus da app '{app}'.\n"
                f"ERROS REAIS DETECTADOS:\n{saude.get('resumo_texto', '')}\n\n"
                f"TENTATIVAS N1 JÁ FEITAS:\n" + "\n".join(f"- {t}" for t in tentativas_n1) + "\n\n"
                + (f"TRECHO DOS ARQUIVOS SUSPEITOS:\n{trecho}\n\n" if trecho else "")
                + f"Comando de teste: {testes}\n"
                "Se um modelo local na esteira SDLC conseguir corrigir isso com um card SDD cirúrgico (1-3 arquivos), "
                "preencha precisa_n2=false e devolva o card SDD completo (Pedido, Spec: card, Nível, Arquivos, Aceite, O QUE, PASSOS, NÃO FAÇA). "
                "Se exigir decisão arquitetural/ambiente fora da esteira, coloque precisa_n2=true.\n"
                'Responda APENAS JSON válido: {"causa_raiz": "...", "precisa_n2": false, "motivo_n2": "", "acao_n2": "...", "card": {"titulo": "...", "descricao": "..."}}'
            )
            chamar = pedir or panteao.pedir_llm
            res_ia = chamar(CATEGORIA, prompt_diag, f"Correção {info['nome']} ({app})", prioridade=PRIORIDADE, timeout=120)
            if res_ia.get("ok"):
                modelo_usado = res_ia.get("model")
                task_id = res_ia.get("task_id")
                parsed = atlas._extrair_json(str(res_ia.get("response") or ""))
                if isinstance(parsed, dict):
                    cr = str(parsed.get("causa_raiz") or "").strip()
                    ac_n2 = str(parsed.get("acao_n2") or "").strip()
                    ia_pediu_n2 = bool(parsed.get("precisa_n2"))
                    if cr or ac_n2:
                        analise_ia = f"Causa raiz (IA): {cr}" + (f" | Ação: {ac_n2}" if ac_n2 else "")
                    card_raw = parsed.get("card")
                    if isinstance(card_raw, dict) and card_raw.get("titulo") and card_raw.get("descricao"):
                        rascunho_ia = _auditar_rascunho(app, manifest, str(card_raw["titulo"]), str(card_raw["descricao"]))
            else:
                tentativas_n1.append(f"Consulta à LLM local falhou/ocupada: {str(res_ia.get('error') or '')[:80]}")
        else:
            tentativas_n1.append("Fila de IA saturada (>=3 tarefas) — seguindo sem bloquear por LLM")

    rascunho = rascunho_ia or _montar_rascunho_correcao(app, manifest, [a for a, _ in nao_resolvidos])

    # Se a LLM gerou card SDD pronto no Odisseu (>=80) e NÃO pediu N2, tenta enviar para a Esteira SDLC local corrigir!
    a_delegar: list[tuple[dict[str, Any], str]] = []
    if nao_resolvidos:
        enviou_esteira = False
        pode_esteira = (
            auto_criar_card
            and not ia_pediu_n2
            and rascunho_ia is not None
            and rascunho_ia.get("pronto_odisseu")
            and str(manifest.get("jira_epic") or "").strip()
            and any(a["tipo"] == "timeout_llm_recorrente" for a, _ in nao_resolvidos)
        )
        if pode_esteira:
            chave_card = f"semideus_autocards_{app}"
            autocards = db.kv_get(chave_card) or {}
            dia = int(agora // 86400)
            if autocards.get("dia") != dia:
                autocards = {"dia": dia, "tipos": []}
            if "timeout_llm_recorrente" not in autocards["tipos"]:
                try:
                    mil = pedir_milagre(app, rascunho_ia["titulo"], rascunho_ia["descricao"], jira=jira)
                    autocards["tipos"].append("timeout_llm_recorrente")
                    db.kv_set(chave_card, autocards)
                    cards_criados.append(mil)
                    enviou_esteira = True
                    tentativas_n1.append(f"Criou card SDD {mil['card_key']} (Odisseu {mil['nota_odisseu']}/100) para a esteira local corrigir")
                    acoes.append(panteao.registrar_acao(
                        agente="semideus",
                        tipo="correcao_esteira_sdd",
                        alvo=f"{app}:{mil['card_key']}",
                        severidade="media",
                        detalhe=analise_ia or "Card SDD de correção gerado pela LLM local",
                        acao_tomada=f"Resolvido em N1: enviou card {mil['card_key']} (nota Odisseu {mil['nota_odisseu']}) para a esteira corrigir",
                        status="tratado",
                        app=app,
                        modelo=modelo_usado,
                        task_id=task_id,
                    ))
                except Exception as e:
                    tentativas_n1.append(f"Tentou enviar card SDD à esteira mas Jira falhou: {str(e)[:100]}")

        for a, motivo in nao_resolvidos:
            if enviou_esteira and a["tipo"] == "timeout_llm_recorrente":
                continue  # Já foi enviado para a esteira local corrigir -> NÃO delega ao N2!
            a_delegar.append((a, motivo))

    # PASSO 3: SÓ DELEGA PARA O N2 O QUE O SEMIDEUS REALMENTE NÃO CONSEGUIU CORRIGIR
    for a, motivo in a_delegar:
        acao_pedida = (
            f"O que {info['nome']} já tentou antes de delegar: {motivo}.\n"
            f"Detalhe do erro: {a['detalhe']}"
            + (f"\n{analise_ia}" if analise_ia else "")
            + "\nCorrigir a causa raiz de forma cirúrgica, adicionar teste verificável e validar segurança."
        )
        del_res = atlas.criar_delegacao(
            origem="semideus",
            app=app,
            alvo=f"{app}:{a['tipo']}",
            prioridade=a["severidade"],
            titulo=f"[{info['nome']}] {a['titulo']}",
            contexto=saude.get("resumo_texto", "")[:1400],
            acao_pedida=acao_pedida[:1400],
            arquivos_sugeridos=str(a.get("arquivos_sugeridos") or ""),
        )
        delegacoes.append(del_res)
        acoes.append(panteao.registrar_acao(
            agente="semideus",
            tipo=a["tipo"],
            alvo=f"{app}:{a['tipo']}",
            severidade=a["severidade"],
            detalhe=f"{motivo} | {a['detalhe']}",
            acao_tomada=f"Não conseguiu corrigir em N1 → Delegado ao N2 ({del_res['delegacao_id']})" + (" [já aberto]" if del_res.get("duplicada") else ""),
            status="delegado",
            app=app,
            modelo=modelo_usado,
            task_id=task_id,
            delegacao_id=del_res["delegacao_id"],
        ))

    db.kv_set(f"semideus_tentativas_{app}", hist_tent)

    if delegacoes:
        status_final = "delegado"
    elif cards_criados:
        status_final = "tratado_esteira"
    else:
        status_final = "autocura"

    # Publica diagnóstico + tentativas + eventual rascunho SDD no chat do Semideus (somente quando algo mudou ou manual!)
    if publicar_no_chat:
        assinatura = hashlib.sha256(
            json.dumps(
                {
                    "status": status_final,
                    "achados": sorted(a["titulo"] for a in achados),
                    "dels": sorted(d["delegacao_id"] for d in delegacoes),
                    "cards": sorted(c["card_key"] for c in cards_criados),
                },
                sort_keys=True,
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest()[:16]
        chave_dedup = f"semideus_diag_chat_sig_{app}"
        if db.kv_get(chave_dedup) != assinatura or usar_llm:
            db.kv_set(chave_dedup, assinatura)
            linhas_msg = [f"🩺 **Diagnóstico & Ação de {info['icone']} {info['nome']} ({app}):**"]
            for a in achados:
                linhas_msg.append(f"- [{a['severidade'].upper()}] {a['titulo']}")
            if tentativas_n1:
                linhas_msg.append("🔧 **O que tentei corrigir primeiro:** " + " · ".join(tentativas_n1))
            if cards_criados:
                linhas_msg.append("✨ **Enviado para a Esteira local corrigir:** " + ", ".join(c["card_key"] for c in cards_criados))
            if delegacoes:
                linhas_msg.append(
                    "📋 **Não consegui corrigir sozinho → Delegado ao N2 (rotina 08:00):** "
                    + ", ".join(d["delegacao_id"] for d in delegacoes)
                )
            elif not cards_criados:
                linhas_msg.append("✅ **Resolvido em N1 sem precisar delegar ao N2!**")
            if analise_ia:
                linhas_msg.append(f"💡 {analise_ia}")
            if modelo_usado:
                db.garantir_modelo(modelo_usado)
            db.execute(
                "INSERT INTO semideuses_chat(app, semideus, papel, conteudo, rascunho_json, modelo, task_id, criado_em) "
                "VALUES(?, ?, 'assistant', ?, ?, ?, ?, ?)",
                (
                    app,
                    info["nome"],
                    "\n".join(linhas_msg),
                    json.dumps(rascunho, ensure_ascii=False) if (rascunho and not cards_criados) else None,
                    modelo_usado,
                    task_id,
                    time.time(),
                ),
            )

    return {
        "ok": True,
        "app": app,
        "semideus": info["nome"],
        "status": status_final,
        "saude": saude,
        "tentativas_n1": tentativas_n1,
        "acoes": acoes,
        "cards_criados": cards_criados,
        "delegacoes": delegacoes,
        "rascunho": rascunho,
    }


def rodar_vigilancia_semideuses() -> dict[str, Any]:
    """Ronda periódica dos Semideuses: vigia erros reais de cada app, tenta autocura segura e delega ao N2."""
    if not _vigia_lock.acquire(blocking=False):
        return {"ok": True, "ocupado": True}
    try:
        apps = [a for a in odisseu._apps_com_sdlc() if a != "esteira-demo"]
        resultados = {}
        for app in apps:
            try:
                r = diagnosticar_e_tratar(app, usar_llm=False, publicar_no_chat=True)
                resultados[app] = {"status": r["status"], "erros": r["saude"]["erros_ativos"], "delegacoes": len(r["delegacoes"])}
            except Exception as e:
                log.warning("Vigilância Semideus %s falhou: %s", app, e)
                resultados[app] = {"status": "erro", "erro": str(e)[:120]}
        try:
            from . import quiron_memoria
            quiron_memoria.ronda(time.time())
        except Exception as e:
            log.warning("Ronda de memória do Quíron falhou: %s", e)
        db.kv_set("semideuses_ultima_vigilia", {"quando": time.time(), "resultados": resultados})
        return {"ok": True, "resultados": resultados}
    finally:
        _vigia_lock.release()


def _loop_vigilancia() -> None:
    time.sleep(25)
    while True:
        try:
            if panteao.ativo():
                rodar_vigilancia_semideuses()
        except Exception:
            log.exception("Semideuses: erro inesperado na vigilância")
        time.sleep(max(120, INTERVALO_VIGIA))


def start_worker() -> None:
    global _worker
    if not panteao.ativo():
        return
    if _worker is not None and _worker.is_alive():
        return
    _worker = threading.Thread(target=_loop_vigilancia, name="semideuses-vigia", daemon=True)
    _worker.start()


def metricas_controle(app: str | None = None) -> dict[str, Any]:
    _sincronizar_status_milagres()
    if app:
        milagres = db.query("SELECT status, nota_odisseu FROM semideuses_milagres WHERE app = ?", (app,))
        chat_row = db.one("SELECT COUNT(*) AS n FROM semideuses_chat WHERE app = ? AND papel = 'user'", (app,))
        acoes = db.query("SELECT status, delegacao_id FROM panteao_acoes WHERE agente = 'semideus' AND app = ?", (app,))
        dels = db.query("SELECT status FROM atlas_delegacoes WHERE origem = 'semideus' AND app = ?", (app,))
    else:
        milagres = db.query("SELECT status, nota_odisseu FROM semideuses_milagres")
        chat_row = db.one("SELECT COUNT(*) AS n FROM semideuses_chat WHERE papel = 'user'")
        acoes = db.query("SELECT status, delegacao_id FROM panteao_acoes WHERE agente = 'semideus'")
        dels = db.query("SELECT status FROM atlas_delegacoes WHERE origem = 'semideus'")

    total = len(milagres)
    enviados = sum(1 for m in milagres if m["status"] == "enviado_jira")
    em_esteira = sum(1 for m in milagres if m["status"] == "em_esteira")
    concluidos = sum(1 for m in milagres if m["status"] == "concluido")
    falhos = sum(1 for m in milagres if m["status"] == "falhou")
    aprov_od = sum(1 for m in milagres if int(m.get("nota_odisseu") or 0) >= 80)
    nota_media = round(sum(int(m.get("nota_odisseu") or 0) for m in milagres) / total, 1) if total else None

    inc = [a for a in acoes if a.get("status") in ("autocura", "tratado", "delegado", "erro")]
    total_inc = len(inc)
    autocuras = sum(1 for a in inc if a.get("status") in ("autocura", "tratado") and not a.get("delegacao_id"))
    n2_tot = len(dels)
    n2_ok = sum(1 for d in dels if d.get("status") == "concluida")
    n2_pend = sum(1 for d in dels if d.get("status") in ("pendente", "em_andamento"))
    base_inc = max(total_inc, n2_tot)

    return {
        "milagres_total": total,
        "enviados_jira": enviados,
        "em_esteira": em_esteira,
        "concluidos": concluidos,
        "falhou": falhos,
        "nota_odisseu_media": nota_media,
        "aprovados_odisseu_pct": round(aprov_od / total * 100, 1) if total else None,
        "concluidos_esteira_pct": round(concluidos / total * 100, 1) if total else None,
        "conversas_total": int((chat_row or {}).get("n") or 0),
        "incidentes_total": total_inc,
        "autocuras": autocuras,
        "autocura_pct": round(autocuras / total_inc * 100, 1) if total_inc else None,
        "delegacoes_n2": n2_tot,
        "n2_pendentes": n2_pend,
        "n2_concluidas": n2_ok,
        "delegacao_n2_pct": round(n2_tot / base_inc * 100, 1) if base_inc else None,
        "solucao_n2_pct": round(n2_ok / n2_tot * 100, 1) if n2_tot else None,
    }


def slos_semideus(saude: dict[str, Any], met: dict[str, Any]) -> dict[str, Any]:
    """4 métricas (SLOs) que cada Semideus acompanha e protege para a sua app."""
    erros = int((saude or {}).get("erros_ativos") or 0)
    nota_od = met.get("nota_odisseu_media")
    auto_pct = met.get("autocura_pct")
    ent_pct = met.get("concluidos_esteira_pct")
    slos = [
        panteao.slo("erros_ativos", "Erros Ativos na App", erros, "", "= 0",
                    erros == 0, critica=(erros >= 2), detalhe=f"status={(saude or {}).get('status', 'ok')}"),
        panteao.slo("nota_odisseu", "Qualidade SDD (Odisseu)", nota_od if nota_od is not None else 100.0, "/100", ">= 80",
                    nota_od is None or nota_od >= 80.0, critica=(nota_od is not None and nota_od < 60.0),
                    detalhe=f"{met.get('milagres_total', 0)} milagres"),
        panteao.slo("autocura_n1", "Autocura N1", auto_pct if auto_pct is not None else 100.0, "%", ">= 50%",
                    auto_pct is None or auto_pct >= 50.0, critica=False,
                    detalhe=f"{met.get('autocuras', 0)}/{met.get('incidentes_total', 0)} resolvidos"),
        panteao.slo("entrega_esteira", "Entrega na Esteira", ent_pct if ent_pct is not None else 100.0, "%", ">= 70%",
                    ent_pct is None or ent_pct >= 70.0, critica=False,
                    detalhe=f"{met.get('concluidos', 0)}/{met.get('milagres_total', 0)} concluídos"),
    ]
    return panteao.avaliar_slos(slos)


def listar_semideuses() -> list[dict[str, Any]]:
    """Retorna todos os projetos SDLC como Semideuses, com lore, contexto, saúde e métricas."""
    _sincronizar_status_milagres()
    apps = odisseu._apps_com_sdlc()
    ordenados = [a for a in ORDEM_SEMIDEUSES if a in apps] + sorted(a for a in apps if a not in ORDEM_SEMIDEUSES)
    ao_vivo = panteao.fila_ao_vivo(CATEGORIA)
    mat_mapa: dict[str, dict[str, Any]] = {}
    try:
        from . import maturidade_semideuses
        for rm in db.query(
            "SELECT app, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, dimensoes_json, alavancas_json, calculado_em "
            "FROM semideus_maturidade"
        ):
            dims_m = json.loads(rm.get("dimensoes_json") or "[]")
            nv_m = maturidade_semideuses.classificar_nivel(float(rm.get("nota_pct") or 0))
            mat_mapa[rm["app"]] = {
                "nivel_int": int(rm["nivel_int"]),
                "nivel_float": float(rm["nivel_float"]),
                "nota_pct": float(rm["nota_pct"]),
                "metricas_ok": int(rm["metricas_ok"]),
                "total_metricas": int(rm.get("total_metricas") or 100),
                "nivel": nv_m,
                "pior_dimensao": min(dims_m, key=lambda x: x["nota_pct"]) if dims_m else None,
                "alavancas": json.loads(rm.get("alavancas_json") or "[]")[:3],
                "calculado_em": float(rm.get("calculado_em") or 0),
            }
    except Exception:
        mat_mapa = {}

    out: list[dict[str, Any]] = []
    for app in ordenados:
        manifest = apps[app]
        info = info_semideus(app)
        sdlc_cfg = manifest.get("sdlc") or {}
        pasta = os.path.expanduser(str(sdlc_cfg.get("pasta") or ""))
        ult = db.one(
            "SELECT card_key, titulo, status, nota_odisseu, atualizado_em "
            "FROM semideuses_milagres WHERE app = ? ORDER BY atualizado_em DESC LIMIT 1",
            (app,),
        )
        saude_cache = db.kv_get(f"semideus_saude_{app}") or {"status": "ok", "erros_ativos": 0, "achados": []}
        met_app = metricas_controle(app)
        av_slos = slos_semideus(saude_cache, met_app)
        if app == "mac-mini":
            from . import talos
            av_slos = talos.slos(time.time())
        out.append({
            **info,
            "jira_epic": str(manifest.get("jira_epic") or ""),
            "pasta": pasta,
            "pasta_existe": bool(pasta and Path(pasta).is_dir()),
            "testes": str(sdlc_cfg.get("testes") or ""),
            "prioridade": PRIORIDADE,
            "metricas": met_app,
            "slos": av_slos["slos"],
            "nota_slos_pct": av_slos["nota_slos_pct"],
            "maturidade": mat_mapa.get(app),
            "saude": {
                "status": saude_cache.get("status", "ok"),
                "erros_ativos": int(saude_cache.get("erros_ativos") or 0),
                "achados": list(saude_cache.get("achados") or [])[:4],
                "verificado_em": saude_cache.get("verificado_em"),
            },
            "ultimo_milagre": ({**ult, "url_jira": _url_jira(ult["card_key"])} if ult else None),
            "ao_vivo": ao_vivo if (ao_vivo.get("status") != "livre" and f"({app})" in str(ao_vivo.get("mensagem", ""))) else {"status": "livre", "mensagem": "Pronto para ouvir sua prece"},
        })
    return out


def estado_completo() -> dict[str, Any]:
    return {
        "timestamp": time.time(),
        "prioridade": PRIORIDADE,
        "ao_vivo": panteao.fila_ao_vivo(CATEGORIA),
        "metricas_globais": metricas_controle(),
        "semideuses": listar_semideuses(),
        "milagres_recentes": listar_milagres(limit=30),
    }


def detalhe_semideus(app: str) -> dict[str, Any]:
    apps = odisseu._apps_com_sdlc()
    if app not in apps:
        raise ValueError(f"app '{app}' não encontrada ou sem bloco sdlc")
    saude = inspecionar_saude_app(app)
    lista = listar_semideuses()
    item = next((s for s in lista if s["app"] == app), None)
    dels = [d for d in atlas.listar_delegacoes(limit=25, origem="semideus") if d.get("app") == app]
    acoes = db.query(
        "SELECT acao_id, tipo, alvo, severidade, detalhe, acao_tomada, delegacao_id, status, atualizado_em "
        "FROM panteao_acoes WHERE agente = 'semideus' AND app = ? ORDER BY atualizado_em DESC LIMIT 25",
        (app,),
    )
    vig = db.kv_get("semideuses_ultima_vigilia") or {}
    return {
        "semideus": item,
        "saude": saude,
        "acoes": acoes,
        "delegacoes": dels,
        "vigilancia": {
            "worker_ativo": bool(_worker is not None and _worker.is_alive()),
            "intervalo_s": INTERVALO_VIGIA,
            "ultima_rodada": vig.get("quando"),
        },
        "historico": historico_chat(app, limit=40),
        "milagres": listar_milagres(app=app, limit=25),
        "ao_vivo": panteao.fila_ao_vivo(CATEGORIA),
    }


def renderizar_pagina_semideus(app_name: str, api_base: str = "/api/semideus") -> str:
    """Gera a página HTML standalone do Semideus para ser servida no `/semideus` de cada aplicação."""
    info = info_semideus(app_name)
    base_limpa = "/" + api_base.strip("/") if api_base.strip("/") else "/api/semideus"
    titulo_pag = f"{info['icone']} {info['nome']} · Semideus ({app_name})"
    cor = str(info.get("cor") or "#60a5fa")
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo_pag}</title>
<style>
:root{{--bg:#f6f7f9;--card:#fff;--fg:#14171c;--muted:#667085;--line:#e4e7ec;--accent:{cor};--ok:#12805c;--warn:#b54708;--bad:#c01048;--chip:#eef2f6}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0f1115;--card:#171a21;--fg:#e8eaee;--muted:#98a2b3;--line:#2a2f3a;--ok:#34d399;--warn:#fbbf24;--bad:#fb7185;--chip:#222733}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}}
main{{max-width:960px;margin:0 auto;padding:18px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:12px}}
.muted{{color:var(--muted)}}.small{{font-size:12px}}
.chip{{display:inline-block;padding:2px 8px;border-radius:999px;background:var(--chip);font-size:12px;margin:2px 4px 0 0}}
.row{{display:flex;gap:8px;flex-wrap:wrap;align-items:center}}
button{{font:inherit;border:1px solid var(--line);background:var(--card);color:var(--fg);padding:6px 12px;border-radius:8px;cursor:pointer}}
button:hover{{border-color:var(--accent)}}button.primary{{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:600}}
button.danger{{color:var(--bad);border-color:var(--bad)}}button:disabled{{opacity:.5;cursor:default}}
input,textarea{{font:inherit;padding:7px 9px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--fg)}}
table{{width:100%;border-collapse:collapse;font-size:13px}}th,td{{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}}
a{{color:var(--accent)}}
#chatBox{{max-height:52vh;overflow:auto;display:flex;flex-direction:column;gap:8px;padding:10px;background:var(--bg);border:1px solid var(--line);border-radius:10px;margin-top:10px}}
#toast{{position:fixed;bottom:16px;left:50%;transform:translateX(-50%);background:var(--fg);color:var(--bg);padding:8px 14px;border-radius:10px;display:none;z-index:9;max-width:90vw}}
</style>
</head>
<body>
<main id="root"><div class="card"><p class="muted">Invocando {info['icone']} {info['nome']}…</p></div></main>
<div id="toast"></div>
<script>
const API_BASE={json.dumps(base_limpa)};
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
const ago=t=>{{if(!t)return"-";const s=Math.round(Date.now()/1000-t);return s<60?s+"s":s<3600?Math.round(s/60)+"min":s<86400?Math.round(s/3600)+"h":Math.round(s/86400)+"d"}};
function toast(m){{const t=document.getElementById("toast");t.textContent=m;t.style.display="block";clearTimeout(t._h);t._h=setTimeout(()=>t.style.display="none",3600)}}
async function req(path,opt={{}}){{
 const r=await fetch(API_BASE+path,{{...opt,headers:{{"Content-Type":"application/json",...(opt.headers||{{}})}}}});
 let d={{}};try{{d=await r.json()}}catch(e){{}}
 if(!r.ok)throw new Error(d.error||d.detail||("HTTP "+r.status));
 return d;
}}
async function carregar(silent){{
 const root=document.getElementById("root");
 const prevMsg=(document.getElementById("msg")||{{}}).value||"";
 const tinhaFoco=document.activeElement&&document.activeElement.id==="msg";
 try{{
  const d=await req("");
  const s=d.semideus||{{}};const hist=d.historico||[];const mils=d.milagres||[];const av=d.ao_vivo||{{}};
  const sd=d.saude||s.saude||{{}};const ach=sd.achados||[];const dels=d.delegacoes||[];const acs=d.acoes||[];
  const vig=d.vigilancia||{{}};const m=s.metricas||{{}};
  const corSt={{enviado_jira:"var(--accent)",em_esteira:"var(--warn)",concluido:"var(--ok)",falhou:"var(--bad)"}};
  const corAc={{autocura:"var(--ok)",tratado:"var(--ok)",delegado:"var(--accent)",erro:"var(--bad)"}};
  const corNota=n=>n>=80?"var(--ok)":n>=50?"var(--warn)":"var(--bad)";
  const corSaude=sd.status==="critico"?"var(--bad)":sd.status==="atencao"?"var(--warn)":"var(--ok)";
  const delsPend=dels.filter(x=>x.status==="pendente"||x.status==="em_andamento");
  root.innerHTML=`<div class="card" style="border-top:4px solid ${{esc(s.cor||'var(--accent)')}}">
   <div class="row" style="justify-content:space-between">
    <div>
     <h2 style="margin:0">${{s.icone||"⚔️"}} ${{esc(s.nome||"Semideus")}} <span class="chip">${{esc(s.app||"")}}</span> <span class="chip" style="color:${{corSaude}}">Saúde: ${{esc(sd.status||"ok")}}${{ach.length?" ("+ach.length+" erro(s))":""}}</span> <span class="chip" style="color:${{vig.worker_ativo?"var(--ok)":"var(--warn)"}}">🤖 Vigília 24/7: ${{vig.worker_ativo?"ativa":"parada"}}${{vig.ultima_rodada?" · há "+ago(vig.ultima_rodada):""}}</span></h2>
     <div class="muted small">${{esc(s.epiteto||"")}} · ${{esc(s.dominio||"")}}</div>
     <div class="small muted" style="margin-top:4px">Épico: <a href="https://feelipflose.atlassian.net/browse/${{esc(s.jira_epic||"")}}" target="_blank" rel="noopener"><b>${{esc(s.jira_epic||"-")}}</b></a> · ✨ ${{m.milagres_total??0}} milagres · 🔧 Autocura: ${{m.autocura_pct==null?"-":m.autocura_pct+"%"}} · 📋 N2 pendentes: ${{delsPend.length}}/${{dels.length}}</div>
    </div>
    <div class="row">
     <button id="diagBtn" class="primary" onclick="diagnosticar()">🩺 Diagnosticar &amp; Tratar agora</button>
     <a href="http://127.0.0.1:3050/#panteao" target="_blank" rel="noopener"><button>⚡ Panteão</button></a>
     <button onclick="carregar()">↻ Atualizar</button>
     <button class="danger" onclick="limparChat()">🗑 Limpar chat</button>
    </div>
   </div>
   ${{ach.length?`<div style="margin-top:8px;padding:8px 10px;border:1px solid ${{corSaude}};border-radius:8px;background:var(--bg)">
    <div class="row" style="justify-content:space-between;margin-bottom:4px">
     <div class="small" style="font-weight:600;color:${{corSaude}}">⚠️ Erros detectados ao vivo (${{ach.length}}):</div>
     <div class="small muted">${{mils.length?`✨ ${{mils.length}} card(s) na Esteira · `:""}}${{delsPend.length?`📋 ${{delsPend.length}} delegação(ões) abertas no N2`:""}}</div>
    </div>
    ${{ach.map(a=>`<div class="small" style="margin-top:4px"><b>[${{esc(a.severidade)}}] ${{esc(a.titulo)}}</b> — <span class="muted">${{esc(a.detalhe)}}</span></div>`).join("")}}
   </div>`:`<div style="margin-top:8px;padding:6px 10px;border:1px solid var(--ok);border-radius:8px;background:var(--bg)" class="small">✅ Nenhum erro crítico ativo detectado na vigília autônoma.</div>`}}
   <details style="margin-top:8px"><summary class="muted small" style="cursor:pointer">📜 Mitologia, filiação &amp; cena na animação</summary>
    <div class="small muted" style="margin-top:4px"><b>Filiação:</b> ${{esc(s.filiacao||"-")}}<br>${{esc(s.historia||"")}}<br><b>Cena (animação):</b> ${{esc(s.visual_animacao||"")}}</div>
   </details>
   ${{(s.exemplos_prece||[]).length?`<div class="row" style="margin-top:8px"><span class="muted small">Perguntas / ideias rápidas:</span><button class="small" onclick="enviarRapido('Quais erros estão acontecendo agora e o que você já fez?')">🩺 Ver erros &amp; ações</button>${{s.exemplos_prece.map(ex=>`<button class="small" onclick="document.getElementById('msg').value=${{esc(JSON.stringify(ex))}};document.getElementById('msg').focus()">${{esc(ex.slice(0,58))}}${{ex.length>58?"…":""}}</button>`).join("")}}</div>`:""}}
   ${{av.status&&av.status!=="livre"?`<div class="small" style="margin-top:6px;color:var(--accent)">⚡ ${{esc(av.mensagem)}}</div>`:""}}
   <div id="chatBox">
    ${{hist.length?hist.map((item,idx)=>{{const eu=item.papel==="user";const r=item.rascunho;const ehUlt=(idx===hist.length-1);return `<div style="align-self:${{eu?"flex-end":"flex-start"}};max-width:92%;background:var(--card);border:1px solid ${{eu?"var(--accent)":"var(--line)"}};border-radius:10px;padding:8px 10px">
     <div class="small muted" style="margin-bottom:4px"><b>${{eu?"👤 Felipe":(s.icone||"⚔️")+" "+esc(s.nome||"Semideus")}}</b> · há ${{ago(item.criado_em)}}${{item.repeticoes?` · <span class="chip">${{item.repeticoes}}x vigílias</span>`:""}}${{item.modelo?` · <span class="chip">${{esc(item.modelo)}}</span>`:""}}</div>
     <div style="white-space:pre-wrap">${{esc(item.conteudo)}}</div>
     ${{r?`<details ${{ehUlt?"open":""}} style="margin-top:8px;padding:8px;border:1px dashed var(--accent);border-radius:8px;background:var(--bg)"><summary style="cursor:pointer;font-weight:600">📜 Rascunho de Milagre: ${{esc(r.titulo)}} <span class="chip" style="color:${{corNota(r.nota_odisseu||0)}}">🧭 Odisseu: ${{r.nota_odisseu??0}}/100</span></summary>
      ${{(r.problemas||[]).length?`<div class="small" style="color:var(--warn);margin:4px 0">Avisos: ${{r.problemas.map(esc).join(" · ")}}</div>`:""}}
      <div style="margin-top:6px"><label class="small muted">Título</label><input id="tit_${{idx}}" style="width:100%;margin-top:2px" value="${{esc(r.titulo)}}"></div>
      <div style="margin-top:6px"><label class="small muted">Descrição SDD</label><textarea id="desc_${{idx}}" rows="7" style="width:100%;margin-top:2px;font-family:ui-monospace,Menlo,monospace;font-size:12px">${{esc(r.descricao)}}</textarea></div>
      <div class="row" style="margin-top:8px"><button class="primary" onclick="pedirMilagre(${{idx}})">✨ Pedir Milagre (Criar Card no Jira)</button></div>
     </details>`:""}}
    </div>`}}).join(""):`<div class="muted small">Converse abaixo sobre erros, melhorias ou ideias — ${{esc(s.nome||"o Semideus")}} diagnostica na hora ou monta o card SDD para a Esteira.</div>`}}
   </div>
   <div class="row" style="margin-top:10px;align-items:flex-end">
    <textarea id="msg" rows="2" style="flex:1;min-width:240px" placeholder="Converse com ${{esc(s.nome||'o Semideus')}}… (Enter envia · Shift+Enter quebra linha)" onkeydown="if(event.key==='Enter'&&!event.shiftKey){{event.preventDefault();enviarChat()}}"></textarea>
    <button id="sendBtn" class="primary" type="button" onclick="enviarChat()">Enviar →</button>
   </div>
   <div id="st" class="small muted" style="margin-top:4px"></div>
  </div>
  <div class="card">
   <h3 style="margin:0 0 8px">🔧 Trabalho Autônomo — Últimas Ações de ${{esc(s.nome||"Semideus")}} (${{acs.length}}) <span class="muted small">vigília automática a cada ${{Math.round((vig.intervalo_s||900)/60)}} min</span></h3>
   <table><tr><th>Quando</th><th>Tipo</th><th>Status</th><th>O que o agente fez</th></tr>
   ${{acs.slice(0,12).map(a=>`<tr><td class="small">há ${{ago(a.atualizado_em)}}</td><td class="small"><code>${{esc(a.tipo)}}</code></td><td><span class="chip" style="color:${{corAc[a.status]||"var(--muted)"}}">${{esc(a.status)}}</span></td><td class="small">${{esc(a.acao_tomada||a.detalhe||"-")}}</td></tr>`).join("")||'<tr><td colspan="4" class="muted">Nenhuma ação autônoma registrada ainda (app saudável ou aguardando primeira ronda).</td></tr>'}}
   </table>
  </div>
  <div class="card">
   <h3 style="margin:0 0 8px">📋 Delegações ao Conselho N2 (${{dels.length}}) <span class="muted small">rotina autônoma 08:00 (launchd) ou botão Chamar N2 no Gateway</span></h3>
   <table><tr><th>Prioridade</th><th>Status</th><th>Tarefa</th><th>Ação pedida / Resolução N2</th><th>Quando</th></tr>
   ${{dels.slice(0,12).map(x=>`<tr><td><span class="chip">${{esc(x.prioridade)}}</span></td><td><span class="chip" style="color:${{x.status==="concluida"?"var(--ok)":"var(--warn)"}}">${{esc(x.status)}}</span></td><td class="small"><b>${{esc(x.titulo)}}</b></td><td class="small">${{esc(x.acao_pedida)}}${{x.resolucao?`<div style="margin-top:4px;color:var(--ok)"><b>N2:</b> ${{esc(x.resolucao)}}</div>`:""}}</td><td class="small">há ${{ago(x.atualizado_em)}}</td></tr>`).join("")||'<tr><td colspan="5" class="muted">Nenhuma delegação N2 aberta para esta app.</td></tr>'}}
   </table>
  </div>
  <div class="card">
   <h3 style="margin:0 0 8px">✨ Milagres Pedidos na Esteira SDLC (${{mils.length}})</h3>
   <table><tr><th>Card</th><th>Título</th><th>Odisseu</th><th>Status</th><th>Atualizado</th></tr>
   ${{mils.map(x=>`<tr><td><a href="${{esc(x.url_jira)}}" target="_blank" rel="noopener"><b>${{esc(x.card_key)}}</b></a></td><td class="small">${{esc(x.titulo)}}</td><td><span class="chip" style="color:${{corNota(x.nota_odisseu||0)}}">${{x.nota_odisseu??0}}/100</span></td><td><span class="chip" style="color:${{corSt[x.status]||"var(--muted)"}}">${{esc(x.status)}}</span></td><td class="small">há ${{ago(x.atualizado_em)}}</td></tr>`).join("")||'<tr><td colspan="5" class="muted">Nenhum milagre criado ainda.</td></tr>'}}
   </table>
  </div>`;
  const inp=document.getElementById("msg");
  if(inp&&prevMsg&&!window._enviando){{inp.value=prevMsg;if(tinhaFoco)inp.focus()}}
  const box=document.getElementById("chatBox");if(box&&!silent)box.scrollTop=box.scrollHeight;
 }}catch(e){{
  if(!silent)root.innerHTML=`<div class="card"><h3 style="margin:0 0 6px">⚠️ Não foi possível conectar ao Semideus</h3><p class="small" style="color:var(--bad)">${{esc(e.message)}}</p><button onclick="carregar()">Tentar novamente</button></div>`;
 }}
}}
function enviarRapido(txt){{const inp=document.getElementById("msg");if(inp){{inp.value=txt;enviarChat()}}}}
async function enviarChat(){{
 if(window._enviando)return;
 const inp=document.getElementById("msg"),btn=document.getElementById("sendBtn"),st=document.getElementById("st"),box=document.getElementById("chatBox");
 const txt=(inp&&inp.value||"").trim();if(!txt){{toast("Escreva sua mensagem primeiro.");return}}
 window._enviando=true;
 if(btn)btn.disabled=true;if(inp){{inp.disabled=true;inp.value=""}}
 if(box){{
  const bolha=document.createElement("div");
  bolha.style.cssText="align-self:flex-end;max-width:92%;background:var(--card);border:1px solid var(--accent);border-radius:10px;padding:8px 10px";
  bolha.innerHTML=`<div class="small muted" style="margin-bottom:4px"><b>👤 Felipe</b> · agora</div><div style="white-space:pre-wrap">${{esc(txt)}}</div>`;
  box.appendChild(bolha);box.scrollTop=box.scrollHeight;
 }}
 let seg=0;const t0=setInterval(()=>{{seg++;if(st)st.textContent="⚡ Processando sua mensagem… ("+seg+"s)"}},1000);
 if(st)st.textContent="⚡ Enviando para o Semideus…";
 try{{
  const r=await req("/chat",{{method:"POST",body:JSON.stringify({{mensagem:txt}})}});
  toast(r.ok?(r.rascunho?"Rascunho de card pronto!":"Resposta recebida"):"Erro: "+(r.error||"falhou"));
  await carregar(false);
 }}catch(e){{
  toast("Erro: "+e.message);
  if(st)st.textContent="Erro: "+e.message;
 }}finally{{
  clearInterval(t0);window._enviando=false;
  const i2=document.getElementById("msg"),b2=document.getElementById("sendBtn");
  if(b2)b2.disabled=false;if(i2){{i2.disabled=false;i2.focus()}}
 }}
}}
async function pedirMilagre(idx){{
 const tit=(document.getElementById("tit_"+idx)?.value||"").trim();
 const desc=(document.getElementById("desc_"+idx)?.value||"").trim();
 if(!tit||!desc){{toast("Preencha título e descrição.");return}}
 if(!confirm("Criar o card '"+tit+"' no Jira agora?"))return;
 try{{
  const r=await req("/milagre",{{method:"POST",body:JSON.stringify({{titulo:tit,descricao:desc}})}});
  toast("✨ Milagre criado: "+r.card_key+" (Odisseu "+r.nota_odisseu+"/100)");
  await carregar(false);
 }}catch(e){{toast("Falhou: "+e.message)}}
}}
async function diagnosticar(){{
 if(window._enviando)return;
 window._enviando=true;
 const st=document.getElementById("st"),dbtn=document.getElementById("diagBtn");
 if(dbtn)dbtn.disabled=true;
 if(st)st.textContent="🩺 Inspecionando erros, aplicando autocura segura e delegando ao N2 se necessário…";
 try{{
  const r=await req("/diagnosticar",{{method:"POST"}});
  toast("🩺 Diagnóstico: "+r.status+" ("+(r.acoes||[]).length+" ações, "+(r.delegacoes||[]).length+" delegações N2)");
  await carregar(false);
 }}catch(e){{toast("Diagnóstico falhou: "+e.message);if(st)st.textContent="Erro: "+e.message}}
 finally{{window._enviando=false;const d2=document.getElementById("diagBtn");if(d2)d2.disabled=false}}
}}
async function limparChat(){{
 if(!confirm("Apagar o histórico deste chat?"))return;
 try{{await req("/limpar-chat",{{method:"POST"}});toast("Chat limpo");await carregar(false)}}catch(e){{toast("Erro: "+e.message)}}
}}
carregar(false);
setInterval(()=>{{
 const inp=document.getElementById("msg");
 if(!document.hidden&&!window._enviando&&!(inp&&inp.value.trim()))carregar(true);
}},10000);
</script>
</body>
</html>"""


def renderizar_widget_semideus(app_name: str, semideus_url: str = "/semideus", api_base: str = "/api/semideus") -> str:
    """JS leve embutido nas páginas já existentes de cada app: botão flutuante + gaveta com o chat do Semideus."""
    info = info_semideus(app_name)
    cor = str(info.get("cor") or "#60a5fa")
    rotulo = f"{info['icone']} {info['nome']}"
    s_url = "/" + semideus_url.strip("/") if semideus_url.strip("/") else "/semideus"
    a_base = "/" + api_base.strip("/") if api_base.strip("/") else "/api/semideus"
    return f"""(function(){{
 if(window.__semideusWidgetLoaded||location.pathname.indexOf({json.dumps(s_url)})===0)return;
 window.__semideusWidgetLoaded=true;
 const COR={json.dumps(cor)},ROTULO={json.dumps(rotulo)},URL={json.dumps(s_url)},API={json.dumps(a_base)};
 const st=document.createElement("style");
 st.textContent=`#gw-semi-btn{{position:fixed;right:18px;bottom:18px;z-index:99998;display:flex;align-items:center;gap:8px;padding:10px 16px;border-radius:999px;border:2px solid ${{COR}};background:#14171c;color:#fff;font:600 14px/1 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;cursor:pointer;box-shadow:0 8px 24px rgba(0,0,0,.28)}}
 #gw-semi-btn:hover{{transform:translateY(-1px)}}
 #gw-semi-badge{{display:none;min-width:18px;height:18px;padding:0 5px;border-radius:999px;background:#e11d48;color:#fff;font-size:11px;align-items:center;justify-content:center}}
 #gw-semi-drawer{{position:fixed;top:0;right:0;bottom:0;width:min(520px,96vw);z-index:99999;background:#0f1115;border-left:3px solid ${{COR}};box-shadow:-12px 0 36px rgba(0,0,0,.45);display:none;flex-direction:column}}
 #gw-semi-bar{{display:flex;justify-content:space-between;align-items:center;padding:8px 12px;background:#171a21;color:#e8eaee;font:600 13px -apple-system,BlinkMacSystemFont,sans-serif;border-bottom:1px solid #2a2f3a}}
 #gw-semi-bar button,#gw-semi-bar a{{color:#e8eaee;background:transparent;border:1px solid #2a2f3a;border-radius:6px;padding:4px 9px;cursor:pointer;text-decoration:none;font-size:12px}}
 #gw-semi-frame{{flex:1;width:100%;border:0;background:#0f1115}}`;
 document.head.appendChild(st);
 const btn=document.createElement("button");
 btn.id="gw-semi-btn";btn.type="button";btn.title="Abrir chat e diagnóstico do Semideus";
 btn.innerHTML=`<span>${{ROTULO}}</span><span id="gw-semi-badge"></span>`;
 const dr=document.createElement("div");dr.id="gw-semi-drawer";
 dr.innerHTML=`<div id="gw-semi-bar"><span>${{ROTULO}} · Assistente do Projeto</span><span style="display:flex;gap:6px"><a href="${{URL}}" target="_blank" rel="noopener">Abrir em aba ↗</a><button type="button" id="gw-semi-close">✕</button></span></div><iframe id="gw-semi-frame" title="${{ROTULO}}"></iframe>`;
 document.body.appendChild(btn);document.body.appendChild(dr);
 const fr=dr.querySelector("#gw-semi-frame");
 const abrir=()=>{{if(!fr.src)fr.src=URL;dr.style.display="flex";btn.style.display="none"}};
 const fechar=()=>{{dr.style.display="none";btn.style.display="flex"}};
 btn.addEventListener("click",abrir);
 dr.querySelector("#gw-semi-close").addEventListener("click",fechar);
 fetch(API).then(r=>r.ok?r.json():null).then(d=>{{
  const n=(d&&d.saude&&d.saude.erros_ativos)||0;
  const b=document.getElementById("gw-semi-badge");
  if(b&&n>0){{b.textContent=String(n);b.style.display="inline-flex"}}
 }}).catch(()=>{{}});
}})();
"""

