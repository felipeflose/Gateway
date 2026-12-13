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

import json
import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any

from . import atlas, audit, db, odisseu, panteao, sdlc_agente

log = logging.getLogger("gateway.semideuses")

CATEGORIA = "semideus"
PRIORIDADE = int(os.environ.get("SEMIDEUS_PRIORIDADE", "1"))  # P1: interativo no chat sem atropelar P0 (Atlas/Cérbero)
JIRA_BASE = os.environ.get("GATEWAY_JIRA_URL", "https://feelipflose.atlassian.net").rstrip("/")

ORDEM_SEMIDEUSES = ("falador", "investigador", "pilulas", "obsidian-graph", "gateway")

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

    return {
        "app": app,
        "epico": epico,
        "pasta": pasta_str,
        "testes": testes,
        "arquivos": arquivos,
        "resumo_doc": resumo_doc,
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
        + f"HISTÓRICO RECENTE DO CHAT:\n{hist_txt}\n\n"
        f"NOVA MENSAGEM DO FELIPE:\n{mensagem}\n\n"
        "REGRAS PARA O CARD SDD:\n"
        "1. Se a ideia do Felipe ainda estiver muito vaga (não dá para saber o comportamento esperado), "
        "faça 1 ou 2 perguntas diretas e coloque pronto_para_card=false.\n"
        "2. Se já der para propor uma primeira versão concreta e pequena (1 a 3 arquivos reais), "
        "preencha pronto_para_card=true com o card completo NO MOLDE EXATO abaixo:\n"
        "Pedido: <1 frase direta>\n"
        "Spec: card\n"
        "Nível: 1\n"
        "Arquivos: <1 a 3 caminhos reais separados por vírgula; use '(novo)' se for arquivo novo>\n"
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
        (app, limit),
    )
    out: list[dict[str, Any]] = []
    for r in reversed(rows):
        rasc = None
        if r.get("rascunho_json"):
            try:
                rasc = json.loads(r["rascunho_json"])
            except Exception:
                rasc = None
        out.append({
            "id": r["id"],
            "app": r["app"],
            "semideus": r["semideus"],
            "papel": r["papel"],
            "conteudo": r["conteudo"],
            "rascunho": rasc,
            "modelo": r.get("modelo"),
            "task_id": r.get("task_id"),
            "criado_em": r["criado_em"],
        })
    return out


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
    labels = [app, "sdlc", "pronto-para-ia"]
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


def metricas_controle(app: str | None = None) -> dict[str, Any]:
    _sincronizar_status_milagres()
    if app:
        milagres = db.query("SELECT status, nota_odisseu FROM semideuses_milagres WHERE app = ?", (app,))
        chat_row = db.one("SELECT COUNT(*) AS n FROM semideuses_chat WHERE app = ? AND papel = 'user'", (app,))
    else:
        milagres = db.query("SELECT status, nota_odisseu FROM semideuses_milagres")
        chat_row = db.one("SELECT COUNT(*) AS n FROM semideuses_chat WHERE papel = 'user'")

    total = len(milagres)
    enviados = sum(1 for m in milagres if m["status"] == "enviado_jira")
    em_esteira = sum(1 for m in milagres if m["status"] == "em_esteira")
    concluidos = sum(1 for m in milagres if m["status"] == "concluido")
    falhos = sum(1 for m in milagres if m["status"] == "falhou")
    aprov_od = sum(1 for m in milagres if int(m.get("nota_odisseu") or 0) >= 80)
    nota_media = round(sum(int(m.get("nota_odisseu") or 0) for m in milagres) / total, 1) if total else None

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
    }


def listar_semideuses() -> list[dict[str, Any]]:
    """Retorna todos os projetos SDLC como Semideuses, com lore, contexto e métricas."""
    _sincronizar_status_milagres()
    apps = odisseu._apps_com_sdlc()
    ordenados = [a for a in ORDEM_SEMIDEUSES if a in apps] + sorted(a for a in apps if a not in ORDEM_SEMIDEUSES)
    ao_vivo = panteao.fila_ao_vivo(CATEGORIA)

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
        out.append({
            **info,
            "jira_epic": str(manifest.get("jira_epic") or ""),
            "pasta": pasta,
            "pasta_existe": bool(pasta and Path(pasta).is_dir()),
            "testes": str(sdlc_cfg.get("testes") or ""),
            "prioridade": PRIORIDADE,
            "metricas": metricas_controle(app),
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
    lista = listar_semideuses()
    item = next((s for s in lista if s["app"] == app), None)
    return {
        "semideus": item,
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
async function carregar(){{
 const root=document.getElementById("root");
 try{{
  const d=await req("");
  const s=d.semideus||{{}};const hist=d.historico||[];const mils=d.milagres||[];const av=d.ao_vivo||{{}};
  const m=s.metricas||{{}};
  const corSt={{enviado_jira:"var(--accent)",em_esteira:"var(--warn)",concluido:"var(--ok)",falhou:"var(--bad)"}};
  const corNota=n=>n>=80?"var(--ok)":n>=50?"var(--warn)":"var(--bad)";
  root.innerHTML=`<div class="card" style="border-top:4px solid ${{esc(s.cor||'var(--accent)')}}">
   <div class="row" style="justify-content:space-between">
    <div>
     <h2 style="margin:0">${{s.icone||"⚔️"}} ${{esc(s.nome||"Semideus")}} <span class="chip">${{esc(s.app||"")}}</span></h2>
     <div class="muted small">${{esc(s.epiteto||"")}} · ${{esc(s.dominio||"")}}</div>
     <div class="small muted" style="margin-top:4px">Épico: <a href="https://feelipflose.atlassian.net/browse/${{esc(s.jira_epic||"")}}" target="_blank" rel="noopener"><b>${{esc(s.jira_epic||"-")}}</b></a> · Testes: <code>${{esc(s.testes||"-")}}</code> · ✨ ${{m.milagres_total??0}} milagres</div>
    </div>
    <div class="row">
     <a href="http://127.0.0.1:3050/#panteao" target="_blank" rel="noopener"><button>⚡ Panteão</button></a>
     <button onclick="carregar()">↻ Atualizar</button>
     <button class="danger" onclick="limparChat()">🗑 Limpar chat</button>
    </div>
   </div>
   <details style="margin-top:8px"><summary class="muted small" style="cursor:pointer">📜 Mitologia, filiação &amp; cena na animação</summary>
    <div class="small muted" style="margin-top:4px"><b>Filiação:</b> ${{esc(s.filiacao||"-")}}<br>${{esc(s.historia||"")}}<br><b>Cena (animação):</b> ${{esc(s.visual_animacao||"")}}</div>
   </details>
   ${{(s.exemplos_prece||[]).length?`<div class="row" style="margin-top:8px"><span class="muted small">Ideias rápidas:</span>${{s.exemplos_prece.map(ex=>`<button class="small" onclick="document.getElementById('msg').value=${{esc(JSON.stringify(ex))}};document.getElementById('msg').focus()">${{esc(ex.slice(0,66))}}${{ex.length>66?"…":""}}</button>`).join("")}}</div>`:""}}
   ${{av.status&&av.status!=="livre"?`<div class="small" style="margin-top:6px;color:var(--accent)">⚡ ${{esc(av.mensagem)}}</div>`:""}}
   <div id="chatBox">
    ${{hist.length?hist.map((item,idx)=>{{const eu=item.papel==="user";const r=item.rascunho;return `<div style="align-self:${{eu?"flex-end":"flex-start"}};max-width:92%;background:var(--card);border:1px solid ${{eu?"var(--accent)":"var(--line)"}};border-radius:10px;padding:8px 10px">
     <div class="small muted" style="margin-bottom:4px"><b>${{eu?"👤 Felipe":(s.icone||"⚔️")+" "+esc(s.nome||"Semideus")}}</b> · ${{ago(item.criado_em)}}${{item.modelo?` · <span class="chip">${{esc(item.modelo)}}</span>`:""}}</div>
     <div style="white-space:pre-wrap">${{esc(item.conteudo)}}</div>
     ${{r?`<div style="margin-top:8px;padding:8px;border:1px dashed var(--accent);border-radius:8px;background:var(--bg)">
      <div class="row" style="justify-content:space-between"><b>📜 Rascunho de Milagre (Card SDD)</b>
      <span class="chip" style="color:${{corNota(r.nota_odisseu||0)}}">🧭 Odisseu: ${{r.nota_odisseu??0}}/100 ${{r.pronto_odisseu?"✓ pronto":"⚠ ajustar"}}</span></div>
      ${{(r.problemas||[]).length?`<div class="small" style="color:var(--warn);margin:4px 0">Avisos: ${{r.problemas.map(esc).join(" · ")}}</div>`:""}}
      <div style="margin-top:6px"><label class="small muted">Título</label><input id="tit_${{idx}}" style="width:100%;margin-top:2px" value="${{esc(r.titulo)}}"></div>
      <div style="margin-top:6px"><label class="small muted">Descrição SDD</label><textarea id="desc_${{idx}}" rows="9" style="width:100%;margin-top:2px;font-family:ui-monospace,Menlo,monospace;font-size:12px">${{esc(r.descricao)}}</textarea></div>
      <div class="row" style="margin-top:8px"><button class="primary" onclick="pedirMilagre(${{idx}})">✨ Pedir Milagre (Criar Card no Jira)</button></div>
     </div>`:""}}
    </div>`}}).join(""):`<div class="muted small">Conte sua ideia abaixo — mesmo vaga — que ${{esc(s.nome||"o Semideus")}} transforma em um card SDD pronto para o 🧭 Odisseu e a Esteira SDLC.</div>`}}
   </div>
   <div class="row" style="margin-top:10px;align-items:flex-end">
    <textarea id="msg" rows="2" style="flex:1;min-width:240px" placeholder="Descreva o que você quer melhorar aqui… (Ctrl+Enter para enviar)" onkeydown="if((event.metaKey||event.ctrlKey)&&event.key==='Enter'){{event.preventDefault();enviarChat()}}"></textarea>
    <button id="sendBtn" class="primary" onclick="enviarChat()">Enviar prece →</button>
   </div>
   <div id="st" class="small muted" style="margin-top:4px"></div>
  </div>
  <div class="card">
   <h3 style="margin:0 0 8px">✨ Milagres Pedidos (${{mils.length}}) <span class="muted small">sincronizado com a Esteira SDLC</span></h3>
   <table><tr><th>Card</th><th>Título</th><th>Odisseu</th><th>Status</th><th>Atualizado</th></tr>
   ${{mils.map(x=>`<tr><td><a href="${{esc(x.url_jira)}}" target="_blank" rel="noopener"><b>${{esc(x.card_key)}}</b></a></td><td class="small">${{esc(x.titulo)}}</td><td><span class="chip" style="color:${{corNota(x.nota_odisseu||0)}}">${{x.nota_odisseu??0}}/100</span></td><td><span class="chip" style="color:${{corSt[x.status]||"var(--muted)"}}">${{esc(x.status)}}</span></td><td class="small">${{ago(x.atualizado_em)}}</td></tr>`).join("")||'<tr><td colspan="5" class="muted">Nenhum milagre criado ainda.</td></tr>'}}
   </table>
  </div>`;
  const box=document.getElementById("chatBox");if(box)box.scrollTop=box.scrollHeight;
 }}catch(e){{
  root.innerHTML=`<div class="card"><h3 style="margin:0 0 6px">⚠️ Não foi possível conectar ao Semideus</h3><p class="small" style="color:var(--bad)">${{esc(e.message)}}</p><button onclick="carregar()">Tentar novamente</button></div>`;
 }}
}}
async function enviarChat(){{
 const inp=document.getElementById("msg"),btn=document.getElementById("sendBtn"),st=document.getElementById("st");
 const txt=(inp&&inp.value||"").trim();if(!txt){{toast("Escreva sua ideia primeiro.");return}}
 btn.disabled=true;inp.disabled=true;st.textContent="⚡ Consultando LLM local pela fila de IA do Gateway (prioridade P1)…";
 try{{
  const r=await req("/chat",{{method:"POST",body:JSON.stringify({{mensagem:txt}})}});
  toast(r.ok?(r.rascunho?"Rascunho de card pronto!":"Resposta recebida"):"Erro: "+(r.error||"falhou"));
  await carregar();
 }}catch(e){{toast("Erro: "+e.message);btn.disabled=false;inp.disabled=false;st.textContent="Erro: "+e.message}}
}}
async function pedirMilagre(idx){{
 const tit=(document.getElementById("tit_"+idx)?.value||"").trim();
 const desc=(document.getElementById("desc_"+idx)?.value||"").trim();
 if(!tit||!desc){{toast("Preencha título e descrição.");return}}
 if(!confirm("Criar o card '"+tit+"' no Jira agora?"))return;
 try{{
  const r=await req("/milagre",{{method:"POST",body:JSON.stringify({{titulo:tit,descricao:desc}})}});
  toast("✨ Milagre criado: "+r.card_key+" (Odisseu "+r.nota_odisseu+"/100)");
  await carregar();
 }}catch(e){{toast("Falhou: "+e.message)}}
}}
async function limparChat(){{
 if(!confirm("Apagar o histórico deste chat?"))return;
 try{{await req("/limpar-chat",{{method:"POST"}});toast("Chat limpo");await carregar()}}catch(e){{toast("Erro: "+e.message)}}
}}
carregar();
</script>
</body>
</html>"""

