"""Panteão do Gateway — Catálogo mitológico, engine compartilhada e telemetria unificada dos 15 Guardiões + 15 N2s.

Cada guardião N1 roda 24/7 no Mac Mini de 16 GB usando automação segura + LLM local pela fila oficial de IA.
Quando um problema exige intervenção arquitetural ou código estrutural, o N1 delega para seu parceiro N2
na fila unificada (`atlas_delegacoes`), atendida diariamente.

Este módulo também expõe todo o contexto histórico e metadados visuais para a futura grande animação do Panteão.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
import urllib.request
from typing import Any

from . import ai_queue, arsenal, atlas, audit, config, db

log = logging.getLogger("gateway.panteao")

PANTEAO: dict[str, dict[str, Any]] = {
    "cerbero": {
        "id": "cerbero",
        "nome": "Cérbero",
        "icone": "🐺",
        "epiteto": "Guardião dos Portões da Fila",
        "dominio": "Fila de IA, Memória 16 GB e Processos Zumbis",
        "prioridade": 0,
        "cor": "#f97316",
        "n2_id": "hades",
        "n2_nome": "Hades",
        "n2_icone": "👑",
        "n2_epiteto": "Senhor das Profundezas da Infraestrutura",
        "relacao_n2": "Cérbero vigia os portões do Submundo para que nenhuma alma zumbi escape; quando o próprio reino das profundezas precisa ser reordenado, Hades intervém.",
        "historia": (
            "Na mitologia grega, Cérbero é o cão de três cabeças filho de Tifão e Equidna, guardião das portas "
            "do Hades. Suas três cabeças simbolizam aqui as três frentes sob sua guarda: a Fila de IA, a Memória RAM "
            "de 16 GB e a caça a Processos Zumbis. Ele impede deadlocks e mantém o fluxo vivo, recorrendo a Hades "
            "quando falhas estruturais exigem reescrever as leis do subsolo."
        ),
        "visual_animacao": "Portão de ferro negro e brasas laranja; Cérbero de três cabeças com placa de status diante da fila de tarefas; coroa sombria de Hades ao fundo quando há delegação N2.",
    },
    "odisseu": {
        "id": "odisseu",
        "nome": "Odisseu",
        "icone": "🧭",
        "epiteto": "O Estrategista dos Cards",
        "dominio": "Jira, Auditoria SDD e Refinamento de Especificações",
        "prioridade": 2,
        "cor": "#38bdf8",
        "n2_id": "atena",
        "n2_nome": "Atena",
        "n2_icone": "🦉",
        "n2_epiteto": "Deusa da Sabedoria e Arquitetura",
        "relacao_n2": "Na Odisseia, Atena é a mentora direta de Odisseu. Ele navega e traduz os enigmas dos cards no Jira; quando a travessia é ambígua demais, invoca Atena.",
        "historia": (
            "Rei de Ítaca e herói da Odisseia de Homero, Odisseu era célebre por sua métis — inteligência prática "
            "para transformar caos em plano executável. No Gateway, ele inspeciona cada card recém-nascido no Jira, "
            "valida arquivos reais e critérios de aceite e reescreve o que veio nebuloso antes que a esteira tropece."
        ),
        "visual_animacao": "Mesa de cartas náuticas azuis e bússola dourada; Odisseu examinando pergaminhos do Jira sob o olhar de uma coruja luminosa de Atena.",
    },
    "atlas": {
        "id": "atlas",
        "nome": "Atlas",
        "icone": "🏛️",
        "epiteto": "O Titã que Sustenta a Esteira",
        "dominio": "Esteira SDLC, Diagnóstico de Erros e Métricas DORA",
        "prioridade": 0,
        "cor": "#34d399",
        "n2_id": "temis",
        "n2_nome": "Têmis",
        "n2_icone": "⚖️",
        "n2_epiteto": "Titânide da Ordem, da Justiça e das Leis",
        "relacao_n2": "Têmis é a Titânide primordial da Ordem Divina e das Leis imutáveis. Atlas sustenta o peso diário da esteira; quando um contrato arquitetural ou lei estrutural se rompe, Têmis intervém para restabelecer a ordem.",
        "historia": (
            "Titã condenado a sustentar a abóbada dos céus sobre os ombros para impedir o colapso cósmico. "
            "No Gateway, Atlas sustenta a Esteira SDLC com prioridade máxima (P0), absorvendo cada falha "
            "de build, teste ou segurança e medindo DORA — e recorre à sua igual primordial Têmis, guardiã "
            "das leis eternas, sempre que as regras estruturais da esteira precisam ser refeitas."
        ),
        "visual_animacao": "Colunas de mármore esmeralda e esfera celeste com engrenagens da esteira girando sobre os ombros de Atlas; a balança dourada de Têmis desce dos céus quando há delegação estrutural.",
    },
    "hestia": {
        "id": "hestia",
        "nome": "Héstia",
        "icone": "🏺",
        "epiteto": "Guardiã da Chama, do SSD e dos Bancos",
        "dominio": "Disco (SSD), PostgreSQL, FKs e Backups no Drive",
        "prioridade": 3,
        "cor": "#f59e0b",
        "n2_id": "hefesto",
        "n2_nome": "Hefesto",
        "n2_icone": "⚒️",
        "n2_epiteto": "Ferreiro das Fundações e Armazenamento",
        "relacao_n2": "Héstia guarda a chama perene do lar doméstico; quando as fundações físicas (tabelas, índices ou espaço em disco) racham, Hefesto entra com a bigorna para reforjar a estrutura.",
        "historia": (
            "Deusa grega do lar, da lareira sagrada e da estabilidade doméstica — a primeira a receber oferendas "
            "em toda casa grega porque, sem a chama acesa, nada funciona. No Mac Mini, Héstia protege o lar dos "
            "dados: impede que o SSD zere e derrube downloads, vigia o PostgreSQL e confere os backups no Drive."
        ),
        "visual_animacao": "Pira de bronze com chama âmbar constante ao lado de ânforas de dados (SSD e PostgreSQL); faíscas da forja de Hefesto acendem quando há delegação estrutural.",
    },
    "egide": {
        "id": "egide",
        "nome": "Égide",
        "icone": "🛡️",
        "epiteto": "O Escudo DevSecOps Contínuo",
        "dominio": "SAST (Bandit), Segredos, SCA, SBOM CycloneDX e Portas",
        "prioridade": 3,
        "cor": "#a855f7",
        "n2_id": "zeus",
        "n2_nome": "Zeus",
        "n2_icone": "⚡",
        "n2_epiteto": "Soberano do Raio Corretivo",
        "relacao_n2": "A Égide é o escudo invencível forjado para Zeus. Ela aparará cada vulnerabilidade, segredo vazado e porta exposta; quando um golpe crítico atravessa, Zeus desce com o raio para corrigir.",
        "historia": (
            "Na Ilíada, a Égide (Aigís) é o escudo impenetrável empunhado por Zeus e emprestado a Atena, capaz "
            "de espalhar pânico nos inimigos e proteger quem está sob sua sombra. No Gateway, Égide executa "
            "varreduras reais (Bandit, Detect-Secrets, SBOM CycloneDX e portas abertas) sobre todas as apps."
        ),
        "visual_animacao": "Escudo púrpura radiante projetando ondas de radar sobre os repositórios; relâmpagos de Zeus piscando quando vulnerabilidades críticas são delegadas.",
    },
    "hermes": {
        "id": "hermes",
        "nome": "Hermes",
        "icone": "⚡",
        "epiteto": "Mensageiro das Apps e Canais",
        "dominio": "WhatsApp (Outbox), Webhooks e Saúde das Apps",
        "prioridade": 3,
        "cor": "#06b6d4",
        "n2_id": "apolo",
        "n2_nome": "Apolo",
        "n2_icone": "☀️",
        "n2_epiteto": "Deus da Clareza e Restauração do Sinal",
        "relacao_n2": "Irmãos olímpicos ligados pela música e pela comunicação: Hermes corre com as mensagens do WhatsApp e webhooks; quando um canal perde a sintonia, Apolo traz luz e restaura a harmonia.",
        "historia": (
            "Filho de Zeus e Maia, Hermes de sandálias aladas atravessava fronteiras entre deuses e mortais "
            "levando mensagens sem jamais se perder. No Gateway, ele vigia a ponte do WhatsApp, destrava filas "
            "de outbox/webhooks e testa o pulso das apps (Falador 8051, OpenMetadata e serviços launchd)."
        ),
        "visual_animacao": "Caduceu ciano com asas pulsando entre nós conectados (WhatsApp, Webhooks, Falador 8051); halo solar de Apolo iluminando conexões restauradas.",
    },
    "prometeu": {
        "id": "prometeu",
        "nome": "Prometeu",
        "icone": "🔥",
        "epiteto": "Portador do Fogo da Inteligência",
        "dominio": "Modelos Locais, Escada SDLC, Benchmarks e Prompts",
        "prioridade": 4,
        "cor": "#ef4444",
        "n2_id": "metis",
        "n2_nome": "Métis",
        "n2_icone": "🧠",
        "n2_epiteto": "Titânide da Prudência e Calibração",
        "relacao_n2": "Prometeu roubou o fogo do Olimpo para dar poder técnico aos mortais; Métis, a titânide da sabedoria estratégica, calibra esse fogo para que cada modelo renda o máximo nos 16 GB.",
        "historia": (
            "Titã visionário ('aquele que pensa antes'), Prometeu desafiou o Olimpo para entregar o fogo e as "
            "artes técnicas à humanidade. No Gateway, ele mede a performance real de cada modelo local na Copa "
            "e na esteira, detecta modelos abaixo de 50% de acerto e calibra a inteligência coletiva do Mac."
        ),
        "visual_animacao": "Tocha flamejante vermelha alimentando cristais de modelos (3B, 7B, 14B) numa balança de precisão sob a constelação pensante de Métis.",
    },
    "argos": {
        "id": "argos",
        "nome": "Argos",
        "icone": "👁️",
        "epiteto": "O Gigante de Cem Olhos das Apps",
        "dominio": "Pulso, Disponibilidade e Saúde das Aplicações Registradas",
        "prioridade": 3,
        "cor": "#10b981",
        "menu_item": "apps",
        "n2_id": "artemis",
        "n2_nome": "Ártemis",
        "n2_icone": "🏹",
        "n2_epiteto": "Caçadora Precisa de Quedas Recorrentes",
        "relacao_n2": "Argos Panoptes mantém cem olhos abertos sobre cada aplicação; quando uma app cai repetidamente e precisa ser rastreada até a causa raiz, Ártemis entra na caçada.",
        "historia": (
            "Na mitologia grega, Argos Panoptes ('o que tudo vê') possuía cem olhos que se revezavam dormindo "
            "para jamais baixar a guarda. No Gateway, ele fica ao lado da aba Apps vigiando continuamente o pulso "
            "de Falador, Investigador, Obsidian Graph, Pílulas e todos os serviços registrados."
        ),
        "visual_animacao": "Cem olhos esmeralda orbitando painéis de pulso das apps; flecha prateada de Ártemis acende quando uma queda recorrente é delegada.",
    },
    "mnemosine": {
        "id": "mnemosine",
        "nome": "Mnemosine",
        "icone": "📜",
        "epiteto": "Titânide da Memória e do Catálogo",
        "dominio": "Catálogo OpenMetadata, Linhagem de Dados e Integridade das FKs",
        "prioridade": 3,
        "cor": "#8b5cf6",
        "menu_item": "catalog",
        "n2_id": "clio",
        "n2_nome": "Clio",
        "n2_icone": "📚",
        "n2_epiteto": "Musa da História e da Linhagem",
        "relacao_n2": "Mnemosine é a Titânide da Memória e mãe das nove Musas; ela mantém o catálogo sincronizado dia e noite, e recorre à sua filha Clio quando a história dos metadados precisa ser restaurada.",
        "historia": (
            "Guardiã da memória cósmica antes mesmo da escrita, Mnemosine impedia que o conhecimento se perdesse "
            "no esquecimento. Ao lado da aba Catálogo, ela vigia o OpenMetadata (8585), re-sincroniza apps "
            "automaticamente e protege todas as chaves estrangeiras do PostgreSQL."
        ),
        "visual_animacao": "Pergaminhos violeta ligados por fios de linhagem ao templo do OpenMetadata; o livro dourado de Clio abre quando há delegação N2.",
    },
    "jano": {
        "id": "jano",
        "nome": "Jano",
        "icone": "🚪",
        "epiteto": "Deus das Portas e das Passagens",
        "dominio": "Porteiro da prod: ramo → QA → main",
        "prioridade": 1,
        "cor": "#d97706",
        "menu_item": "jano",
        "n2_id": "hecate",
        "n2_nome": "Hécate",
        "n2_icone": "🗝️",
        "n2_epiteto": "Senhora das Encruzilhadas",
        "relacao_n2": "Jano olha para os dois lados da porta; quando uma entrega emperra, Hécate, que conhece toda encruzilhada, aponta o caminho.",
        "historia": "Com uma face no QA e outra na prod, Jano só abre a porta para o que passou.",
        "visual_animacao": "Duas faces cor de âmbar diante de um arco: a chave abre a porta do QA antes da porta da prod.",
    },
    "nemesis": {
        "id": "nemesis",
        "nome": "Nêmesis",
        "icone": "⚖️",
        "epiteto": "Deusa do Equilíbrio e da Auditoria",
        "dominio": "Auditoria de Eventos, Acessos Negados, Latência e Retenção",
        "prioridade": 3,
        "cor": "#ec4899",
        "menu_item": "audit",
        "n2_id": "dike",
        "n2_nome": "Dike",
        "n2_icone": "🔮",
        "n2_epiteto": "Deusa da Justiça e Conformidade",
        "relacao_n2": "Nêmesis vigia o equilíbrio diário dos registros e expurga excessos; quando uma anomalia de segurança ou taxa crítica de erros quebra o equilíbrio, Dike assume o julgamento estrutural.",
        "historia": (
            "Personificação do equilíbrio implacável e da medida justa na Grécia antiga, Nêmesis observava cada "
            "ação para que nenhum excesso passasse despercebido. Ao lado da aba Auditoria, ela mede erros 24h, "
            "bloqueios de autenticação, latências e mantém a retenção de 30 dias limpa."
        ),
        "visual_animacao": "Balança magenta de luz pesando eventos de auditoria em fluxo contínuo; o cristal de Dike brilha quando anomalias são delegadas.",
    },
    "arquimedes": {
        "id": "arquimedes",
        "nome": "Arquimedes",
        "icone": "📐",
        "epiteto": "Geômetra e Guardião da Arquitetura Viva",
        "dominio": "Mapa Arquitetural, Validação % dos 8 Pilares e Conselho N2 Offline",
        "prioridade": 3,
        "cor": "#0ea5e9",
        "menu_item": "arquitetura",
        "n2_id": "euclides",
        "n2_nome": "Euclides",
        "n2_icone": "🏛️",
        "n2_epiteto": "Autor dos Elementos e Axiomas Estruturais",
        "relacao_n2": "Arquimedes mede ao vivo cada pilar e engrenagem do ecossistema com alavancas e testes reais; quando um axioma estrutural se rompe (<50%), recorre a Euclides para reconstruir os fundamentos.",
        "historia": (
            "Maior matemático e engenheiro da Antiguidade, Arquimedes de Siracusa unia teoria geométrica à "
            "prática concreta ('dai-me um ponto de apoio e moverei o mundo'). Ao lado da aba Arquitetura, ele "
            "desenha todo o sistema ao vivo, valida cada um dos 8 pilares em % com verificações reais e vigia "
            "o Conselho N2 offline (launchd 08:00), chamando Euclides quando uma base estrutural precisa ser refeita."
        ),
        "visual_animacao": "Compasso e planta geométrica azul-celeste ligando os 8 pilares luminosos com porcentagens ao vivo; os pergaminhos axiomáticos de Euclides brilham quando há delegação estrutural.",
    },
    "demeter": {
        "id": "demeter",
        "nome": "Deméter",
        "icone": "🌿",
        "epiteto": "Deusa dos Celeiros e Guardiã dos Bancos",
        "dominio": "PostgreSQL 16 (todos os bancos), Chaves Primárias, FKs, Órfãos, Diagramas ER e Backups",
        "prioridade": 3,
        "cor": "#16a34a",
        "menu_item": "bancos",
        "n2_id": "persefone",
        "n2_nome": "Perséfone",
        "n2_icone": "🌾",
        "n2_epiteto": "Rainha das Profundezas e da Renovação Estrutural",
        "relacao_n2": "Deméter guarda os celeiros de dados (bancos PostgreSQL, chaves, diagramas e backups); quando as raízes profundas exigem migração, limpeza de órfãos ou restauração de backup, sua filha Perséfone entra nas profundezas.",
        "historia": (
            "Deusa grega da agricultura, dos celeiros sagrados e da abundância ordenada, Deméter garantia que "
            "nenhuma colheita se perdesse no inverno. Ao lado da aba Bancos, ela vigia cada banco PostgreSQL "
            "do Mac (gateway_db, falador_db, investigador_db, obsidian_graph_db, pilulas_db), gera diagramas "
            "ER e confere backups no Drive, chamando sua filha Perséfone (N2) diante de dívidas estruturais."
        ),
        "visual_animacao": "Celeiro verde-esmeralda com silos de dados PostgreSQL interligados por raízes luminosas (FKs); a coroa de grãos de Perséfone brilha no subsolo quando há delegação N2.",
    },
    "socrates": {
        "id": "socrates",
        "nome": "Sócrates",
        "icone": "🗣️",
        "epiteto": "O Moscardo de Atenas — Questionador Incansável de KPIs",
        "dominio": "Cobrança Contínua de Todas as Métricas (Sócrates → Olimpo → N1 → N2)",
        "prioridade": 4,
        "cor": "#f43f5e",
        "menu_item": "olimpo",
        "n2_id": "platao",
        "n2_nome": "Platão",
        "n2_icone": "📖",
        "n2_epiteto": "Arquiteto da República Ideal",
        "relacao_n2": "Sócrates é o 'moscardo' humano que anda sem parar pela praça questionando cada métrica do Olimpo até forçar os N1s e N2s a agirem; quando um problema vira crônico, seu discípulo Platão (N2) redesenha o modelo ideal.",
        "historia": (
            "Na Apologia de Platão, Sócrates se descreveu como o 'moscardo de Atenas': o humano mais incômodo "
            "da Antiguidade, cuja missão era não deixar a cidade dormir em berço esplêndido, questionando "
            "governantes e deuses sem parar. No Gateway, ele usa uma LLM pequena dedicada (juiz_kpi) para "
            "julgar cada KPI como BOM, ATENCAO ou RUIM e disparar a cobrança em cascata: Sócrates → Olimpo → N1 → N2."
        ),
        "visual_animacao": "Filósofo humano de túnica carmesim andando sem parar entre os templos com uma lanterna de perguntas ('Por quê?'), acendendo setas luminosas que correm do Olimpo aos N1s e destes aos N2s.",
    },
    "caronte": {
        "id": "caronte",
        "nome": "Caronte",
        "icone": "⛵",
        "epiteto": "O Barqueiro dos Erros",
        "dominio": "Travessia dos erros para o Tártaro: quem pediu e o que pediu",
        "prioridade": 1,
        "cor": "#94a3b8",
        "menu_item": "caronte",
        "n2_id": "erebo",
        "n2_nome": "Érebo",
        "n2_icone": "🌑",
        "n2_epiteto": "A Escuridão de Onde Tudo Vem",
        "relacao_n2": "Caronte é filho de Érebo; quando um erro chega sem rosto, o pai, que conhece tudo o que está no escuro, diz de onde ele veio.",
        "historia": "Só leva na barca quem paga duas moedas: quem pediu e o que pediu. Sem elas o erro espera na margem, à vista, até alguém descobrir.",
        "visual_animacao": "Barca escura num rio prateado; o barqueiro estende a mão e duas moedas acendem antes de o erro embarcar.",
    },
}

ORDEM_PANTEAO = ("cerbero", "odisseu", "atlas", "hestia", "egide", "hermes", "prometeu", "argos", "mnemosine", "nemesis", "arquimedes", "demeter", "socrates", "jano", "caronte")


def ativo() -> bool:
    return os.environ.get("GATEWAY_PANTEAO", "1") != "0"


def pausado(agente: str) -> bool:
    return bool(db.kv_get(f"{agente}_pausado", False))


def set_pausado(agente: str, valor: bool) -> dict:
    db.kv_set(f"{agente}_pausado", bool(valor))
    marcar_passo(agente, "pausado" if valor else "retomado", detalhe="Pausado manualmente" if valor else "Retomado manualmente")
    audit.record(agente, "pausado" if valor else "retomado", status="ok")
    return {"ok": True, "agente": agente, "pausado": bool(valor)}


def _app_valida_fk(app: str | None) -> str | None:
    if not app:
        return None
    row = db.one("SELECT name FROM apps WHERE name=?", (app,))
    return row["name"] if row else None


def marcar_passo(
    agente: str,
    etapa: str,
    alvo: str = "",
    detalhe: str = "",
    *,
    modelo: str | None = None,
    progresso: str | None = None,
) -> None:
    agora = time.time()
    meta = PANTEAO.get(agente, {})
    kv_est = f"{agente}_estado"
    est = db.kv_get(kv_est) or {}
    est.update({
        "etapa": etapa,
        "alvo_atual": alvo,
        "detalhe_atual": detalhe[:240],
        "modelo": modelo or est.get("modelo") or atlas.modelo_preferido(),
        "prioridade": meta.get("prioridade", 3),
        "pausado": pausado(agente),
        "atualizado_em": agora,
    })
    if progresso is not None:
        est["progresso"] = progresso
    db.kv_set(kv_est, est)

    kv_p = f"{agente}_passos"
    passos = db.kv_get(kv_p) or []
    passos.append({"ts": agora, "etapa": etapa, "alvo": alvo, "detalhe": detalhe[:240], "modelo": modelo or ""})
    db.kv_set(kv_p, passos[-30:])


def registrar_acao(
    *,
    agente: str,
    tipo: str,
    alvo: str,
    severidade: str,
    detalhe: str,
    acao_tomada: str,
    status: str = "autocura",
    app: str | None = None,
    modelo: str | None = None,
    task_id: str | None = None,
    delegacao_id: str | None = None,
    bucket_min: int = 30,
) -> dict:
    agora = time.time()
    slot = int(agora // max(60, bucket_min * 60))
    aid = hashlib.sha256(f"{agente}|{tipo}|{alvo}|{slot}".encode("utf-8", errors="ignore")).hexdigest()[:16]
    app_fk = _app_valida_fk(app)
    if modelo:
        db.garantir_modelo(modelo)
    db.execute(
        "INSERT OR REPLACE INTO panteao_acoes("
        "acao_id, agente, tipo, app, alvo, severidade, detalhe, acao_tomada, modelo, task_id, delegacao_id, "
        "status, criado_em, atualizado_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE((SELECT criado_em FROM panteao_acoes WHERE acao_id=?), ?), ?)",
        (aid, agente, tipo, app_fk, alvo[:120], severidade, detalhe[:600], acao_tomada[:600],
         modelo, task_id, delegacao_id, status, aid, agora, agora),
    )
    audit.record(agente, tipo, app=app_fk, target=alvo[:120], kind=status, status="ok" if status != "erro" else "erro")
    if status == "erro":
        try:
            from . import tartaro
            tartaro.registrar_erro(
                origem="panteao",
                agente=agente,
                app=app_fk,
                modelo=modelo,
                task_id=task_id,
                delegacao_id=delegacao_id,
                acao_origem=f"{tipo}:{alvo}",
                erro_bruto=detalhe,
                severidade=severidade,
            )
        except Exception:
            pass
    return {"acao_id": aid, "agente": agente, "tipo": tipo, "alvo": alvo, "status": status, "acao_tomada": acao_tomada, "delegacao_id": delegacao_id}


def pedir_llm(
    agente: str,
    prompt: str,
    titulo: str,
    *,
    modelo: str | None = None,
    prioridade: int | None = None,
    timeout: int = 600,
) -> dict:
    """Chama a LLM local exclusivamente pela fila oficial de IA do Gateway (arma + manual .md via Prometeu)."""
    meta = PANTEAO.get(agente, {})
    prio = meta.get("prioridade", 3) if prioridade is None else int(prioridade)
    if agente == "socrates":
        from . import cerbero, macmem
        if macmem.ativo() and cerbero.memoria_apertada():      # entraria na fila só para o Cérbero derrubar
            return {"ok": False, "error": "cancelada: memória apertada, o Sócrates espera", "response": "",
                    "model": modelo, "task_id": None, "priority": prio}
    try:
        from . import prometeu
        m, prompt_final, opts, combate = prometeu.preparar_combate(agente, prompt, modelo_override=modelo)
    except Exception:
        m = modelo or atlas.modelo_preferido()
        prompt_final = prompt
        opts = {"temperature": 0.2, "num_ctx": 8192, "num_predict": 1200}
        combate = {"playbook_versao": None}
    from . import zeus_ordem
    ordem = zeus_ordem.perguntar(agente, titulo)
    if not ordem["aprova"]:
        return {"ok": False, "error": f"Zeus: {ordem['porque']}", "response": "", "model": m, "task_id": None, "priority": prio}
    if ordem["quem"] != "ninguem":
        prompt_final = f"[ZEUS · ORDEM] {ordem['porque']}\n\n{prompt_final}"
    from . import zeus_haiku
    prompt_final = zeus_haiku.aviso(agente) + prompt_final      # todo agente sabe como pedir prioridade ao Zeus
    payload = {"prompt": prompt_final, "options": opts}
    titulo_completo = f"{meta.get('nome', agente)}: {titulo[:80]}"

    try:
        q = ai_queue.get_queue()
        if getattr(q, "_worker", None) is not None and q._worker.is_alive():
            duplicada = None
            if hasattr(q, "_lock") and hasattr(q, "_heap"):
                with q._lock:
                    existentes = [getattr(q, "_active", None), *q._heap]
                duplicada = next(
                    (t for t in existentes if t and t.category == agente and t.title == titulo_completo and t.status in ("queued", "running")),
                    None,
                )
            if duplicada is not None:
                task = duplicada
            else:
                app_admin = {"name": "admin", "admin": True, "manifest": {}}
                from . import zeus_porta
                with zeus_porta.ja_autorizado():      # o Zeus já respondeu lá em cima, com o título do pedido
                    task = q.submit(
                        app_admin, kind="generate", model=m, payload=payload,
                        category=agente, title=titulo_completo, priority=prio,
                        caller=agente, acao=f"panteao_{agente}",
                    )
            res = task.future.result(timeout=timeout)
            texto = (res or {}).get("response", "") if isinstance(res, dict) else str(res or "")
            if not texto.strip():
                err_txt = getattr(task, "error", None) or "resposta vazia"
                try:
                    from . import tartaro
                    tartaro.registrar_erro(
                        origem="panteao",
                        agente=agente,
                        modelo=m,
                        task_id=task.task_id,
                        acao_origem=f"pedir_llm:{titulo[:60]}",
                        erro_bruto=err_txt,
                        playbook_versao=combate.get("playbook_versao"),
                    )
                except Exception:
                    pass
                if agente != "prometeu":
                    try:
                        from . import prometeu
                        prometeu.provocar_arma(agente, f"falha na fila ({err_txt})", modelo_atual=m)
                    except Exception:
                        pass
                return {"ok": False, "error": err_txt, "response": "", "model": m, "task_id": task.task_id, "priority": task.priority}
            zeus_haiku.ouvir(agente, texto)
            return {"ok": True, "response": texto, "model": m, "task_id": task.task_id, "priority": task.priority, "playbook_versao": combate.get("playbook_versao")}
    except Exception as e:
        # sem reenvio por HTTP: cancelado, recusado ou falhado aqui, tenta no próximo ciclo (lei da fila)
        log.info("Panteão %s: pedido não concluído: %s", agente, e)
        return {"ok": False, "error": str(e)[:300] or "cancelada", "response": "", "model": m, "task_id": None,
                "priority": prio}

    url = f"http://{config.HOST}:{config.PORT}/v1/ai/generate"
    headers = {"Authorization": f"Bearer {config.env('ADMIN_TOKEN')}", "Content-Type": "application/json"}
    corpo = {"model": m, "prompt": prompt_final, "category": agente, "title": titulo_completo, "priority": prio, "wait": True, "options": payload["options"]}
    try:
        req = urllib.request.Request(url, headers=headers, data=json.dumps(corpo).encode("utf-8"))
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        txt = data.get("response", "")
        if not txt.strip():
            try:
                from . import tartaro
                tartaro.registrar_erro(
                    origem="panteao",
                    agente=agente,
                    modelo=m,
                    task_id=data.get("task_id"),
                    acao_origem=f"pedir_llm_http:{titulo[:60]}",
                    erro_bruto="resposta vazia",
                    playbook_versao=combate.get("playbook_versao"),
                )
            except Exception:
                pass
            return {"ok": False, "error": "resposta vazia", "response": "", "model": m, "task_id": data.get("task_id"), "priority": prio}
        zeus_haiku.ouvir(agente, txt)
        return {"ok": True, "response": txt, "model": m, "task_id": data.get("task_id"), "priority": prio}
    except Exception as e:
        try:
            from . import tartaro
            tartaro.registrar_erro(
                origem="panteao",
                agente=agente,
                modelo=m,
                acao_origem=f"pedir_llm_http:{titulo[:60]}",
                erro_bruto=str(e)[:300],
                playbook_versao=combate.get("playbook_versao"),
            )
        except Exception:
            pass
        return {"ok": False, "error": str(e)[:300], "response": "", "model": m, "task_id": None, "priority": prio}


def fila_ao_vivo(agente: str) -> dict:
    agora = time.time()
    try:
        q = ai_queue.get_queue()
        with q._lock:
            at = q._active
            fila = list(q._heap)
        av = q.ao_vivo()
    except Exception:
        return {"status": "livre", "mensagem": "Sem tarefa ativa na fila"}
    if at and at.category == agente:
        segs = round(max(0.0, agora - (at.started_at or at.created_at)), 1)
        tail = (av or {}).get("tail", "") if av and av.get("task_id") == at.task_id else ""
        chars = int((av or {}).get("chars", 0)) if av and av.get("task_id") == at.task_id else 0
        return {"status": "gerando_llm", "task_id": at.task_id, "model": at.model, "priority": at.priority,
                "segundos": segs, "chars": chars, "tail": tail[-500:],
                "mensagem": f"Gerando em {at.model} (P{at.priority}) há {segs}s · {chars} chars"}
    na_fila = [t for t in fila if t.category == agente and t.status == "queued"]
    if na_fila:
        t = sorted(na_fila, key=lambda x: (x.priority, x.seq))[0]
        esp = round(max(0.0, agora - t.created_at), 1)
        return {"status": "na_fila", "task_id": t.task_id, "model": t.model, "priority": t.priority,
                "segundos": esp, "mensagem": f"Na fila P{t.priority} há {esp}s"}
    return {"status": "livre", "mensagem": "Sem tarefa ativa na fila"}


def slo(
    sid: str,
    nome: str,
    valor: float | int | str | None,
    unidade: str,
    meta: str,
    ok: bool,
    *,
    critica: bool = False,
    detalhe: str = "",
) -> dict[str, Any]:
    """Cria um indicador de SLO padronizado para qualquer agente do Panteão."""
    sev = "ok" if ok else ("critica" if critica else "atencao")
    return {
        "id": sid,
        "nome": nome,
        "valor": valor,
        "unidade": unidade,
        "meta": meta,
        "ok": bool(ok),
        "severidade": sev,
        "detalhe": detalhe[:180],
    }


def avaliar_slos(lista: list[dict[str, Any]]) -> dict[str, Any]:
    """Consolida o placar de metas (0–100%) de um agente a partir da sua lista de SLOs."""
    total = len(lista)
    ok_n = sum(1 for x in lista if x.get("ok"))
    violados = [x for x in lista if not x.get("ok")]
    criticos = [x for x in violados if x.get("severidade") == "critica"]
    return {
        "slos": lista,
        "ok_count": ok_n,
        "total": total,
        "nota_slos_pct": round(ok_n / total * 100, 1) if total else 100.0,
        "violados": violados,
        "criticos": criticos,
    }


def cuidar_slos(
    agente: str,
    slos: list[dict[str, Any]],
    *,
    acoes_n1: dict[str, Any] | None = None,
    reavaliar_fn: Any = None,
    arquivos_sugeridos: str = "",
    delegar_criticos: bool = True,
) -> dict[str, Any]:
    """Laço fechado de controle: analisa metas → tenta corrigir em N1 → reavalia → só delega se crítico persistir."""
    av_antes = avaliar_slos(slos)
    acoes_tomadas: list[dict[str, Any]] = []
    delegacoes: list[dict[str, Any]] = []
    tentativas: dict[str, str] = {}

    if av_antes["violados"] and acoes_n1:
        for item in av_antes["violados"]:
            fn = acoes_n1.get(item["id"])
            if not fn:
                continue
            try:
                res_txt = str(fn(item) or "autocura executada")
                tentativas[item["id"]] = res_txt
                acoes_tomadas.append(registrar_acao(
                    agente=agente,
                    tipo=f"slo_{item['id']}",
                    alvo=f"{agente}:{item['id']}",
                    severidade="media" if item["severidade"] != "critica" else "alta",
                    detalhe=f"SLO '{item['nome']}' fora da meta ({item['valor']}{item['unidade']} vs {item['meta']})",
                    acao_tomada=f"Autocura N1 para recuperar meta: {res_txt[:220]}",
                    status="autocura",
                ))
            except Exception as e:
                tentativas[item["id"]] = f"falhou: {str(e)[:120]}"

    av_depois = avaliar_slos(reavaliar_fn()) if (reavaliar_fn and tentativas) else av_antes

    if delegar_criticos and av_depois["criticos"]:
        for item in av_depois["criticos"]:
            tent = tentativas.get(item["id"]) or "monitoramento sem remediação automática aplicável"
            d = atlas.criar_delegacao(
                alvo=f"{agente}:slo:{item['id']}",
                titulo=f"[{PANTEAO.get(agente, {}).get('nome', agente)}] SLO '{item['nome']}' crítico ({item['valor']}{item['unidade']} vs {item['meta']})",
                acao_pedida=(
                    f"Meta '{item['nome']}' violada: atual={item['valor']}{item['unidade']} (meta {item['meta']}). "
                    f"O que o guardião já tentou em N1: {tent}. Detalhe: {item.get('detalhe', '')}"
                ),
                contexto=json.dumps(item, ensure_ascii=False),
                prioridade="alta",
                arquivos_sugeridos=arquivos_sugeridos,
                origem=agente,
            )
            delegacoes.append(d)
            if not d.get("duplicada"):
                acoes_tomadas.append(registrar_acao(
                    agente=agente,
                    tipo=f"slo_critico_{item['id']}",
                    alvo=f"{agente}:{item['id']}",
                    severidade="alta",
                    detalhe=f"Após N1 ({tent[:100]}), SLO continuou em {item['valor']}{item['unidade']} (meta {item['meta']})",
                    acao_tomada=f"Delegado ao N2 ({d['delegacao_id']})",
                    delegacao_id=d["delegacao_id"],
                    status="delegado",
                ))

    return {
        "avaliacao": av_depois,
        "tentativas": tentativas,
        "acoes": acoes_tomadas,
        "delegacoes": delegacoes,
    }


def metricas_agente(agente: str) -> dict:
    """Mesmas 3 métricas de controle para qualquer agente em `panteao_acoes` + delegações N2."""
    acoes = db.query("SELECT status, delegacao_id FROM panteao_acoes WHERE agente = ?", (agente,))
    dels = db.query("SELECT status FROM atlas_delegacoes WHERE origem = ?", (agente,))

    incidentes = [a for a in acoes if a.get("status") in ("autocura", "tratado", "delegado", "erro")]
    total_inc = len(incidentes)
    sozinho = sum(1 for a in incidentes if a.get("status") in ("autocura", "tratado") and not a.get("delegacao_id"))
    delegados_inc = sum(1 for a in incidentes if a.get("status") == "delegado" or a.get("delegacao_id"))

    n2_total = len(dels)
    n2_concluidas = sum(1 for d in dels if d.get("status") == "concluida")
    n2_pendentes = sum(1 for d in dels if d.get("status") in ("pendente", "em_andamento"))

    base = max(total_inc, n2_total)
    return {
        "total_incidentes": total_inc,
        "resolvidos_sozinho": sozinho,
        "solucao_pct": round(sozinho / total_inc * 100, 1) if total_inc else None,
        "delegados": max(delegados_inc, n2_total),
        "delegacao_n2_pct": round(max(delegados_inc, n2_total) / base * 100, 1) if base else None,
        "n2_total": n2_total,
        "n2_concluidas": n2_concluidas,
        "n2_pendentes": n2_pendentes,
        "solucao_n2_pct": round(n2_concluidas / n2_total * 100, 1) if n2_total else None,
    }


def estado_agente_generico(agente: str, worker_ref: Any = None, extra: dict | None = None) -> dict:
    est = db.kv_get(f"{agente}_estado") or {}
    est.setdefault("etapa", "vigiando")
    est["pausado"] = pausado(agente)
    est["prioridade"] = PANTEAO[agente]["prioridade"]
    est["worker_ativo"] = bool(worker_ref is not None and worker_ref.is_alive())
    return {
        "meta": PANTEAO[agente],
        "estado": est,
        "metricas": metricas_agente(agente),
        "acoes": db.query("SELECT * FROM panteao_acoes WHERE agente = ? ORDER BY atualizado_em DESC LIMIT 40", (agente,)),
        "delegacoes": atlas.listar_delegacoes(limit=30, origem=agente),
        "diagnostico_ia": db.kv_get(f"{agente}_diagnostico") or {},
        "ao_vivo": fila_ao_vivo(agente),
        "passos": list(reversed((db.kv_get(f"{agente}_passos") or [])[-20:])),
        **(extra or {}),
    }


def estado_completo_panteao() -> dict:
    """Snapshot unificado de TODOS os 15 Guardiões N1 + 15 Parceiros N2 + Semideuses + Arsenal de Armas."""
    from . import argos, arquimedes, cerbero, caronte, demeter, egide, hermes, hestia, jano_guardiao, mnemosine, nemesis, odisseu, prometeu, semideuses, socrates

    c_st = cerbero.estado_completo()
    o_st = odisseu.estado_completo()
    a_st = atlas.estado_completo()
    h_st = hestia.estado_completo()
    e_st = egide.estado_completo()
    hm_st = hermes.estado_completo()
    p_st = prometeu.estado_completo()
    ar_st = argos.estado_completo()
    mn_st = mnemosine.estado_completo()
    ne_st = nemesis.estado_completo()
    dm_st = demeter.estado_completo()
    ja_st = jano_guardiao.estado_completo()
    cr_st = caronte.estado_completo()
    semideuses_lista = semideuses.listar_semideuses()
    armas_inv = arsenal.inventario_arsenal()
    aq_st = arquimedes.estado_completo(estados={
        "cerbero": c_st, "odisseu": o_st, "atlas": a_st, "hestia": h_st, "egide": e_st,
        "hermes": hm_st, "prometeu": p_st, "argos": ar_st, "mnemosine": mn_st, "nemesis": ne_st,
        "demeter": dm_st, "jano": ja_st, "caronte": cr_st, "semideuses": semideuses_lista, "arsenal": armas_inv,
    })
    modelo_titular = atlas.modelo_preferido()
    armas_por_ag = {x["agente"]: x for x in ((p_st.get("matriz_agentes") or {}).get("agentes") or [])}

    mat_por_ag: dict[str, dict[str, Any]] = {}
    try:
        from .maturidade.base import classificar_nivel as _cls_nv
        for r in db.query(
            "SELECT agente, nivel_int, nivel_float, nota_pct, metricas_ok, "
            "total_metricas, dimensoes_json, alavancas_json, calculado_em FROM agente_maturidade"
        ):
            dims = json.loads(r.get("dimensoes_json") or "[]")
            alav = json.loads(r.get("alavancas_json") or "[]")
            nota = float(r.get("nota_pct") or 0.0)
            nv = _cls_nv(nota)
            m_warn = sum(int(d.get("warn") or 0) for d in dims)
            m_bad = sum(int(d.get("bad") or 0) for d in dims)
            mat_por_ag[str(r["agente"])] = {
                "agente": str(r["agente"]),
                "nivel_int": int(r.get("nivel_int") or 0),
                "nivel_float": float(r.get("nivel_float") or 0.0),
                "nivel_nome": str(nv["nome"]),
                "nivel": nv,
                "nivel_info": nv,
                "nota_pct": nota,
                "metricas_ok": int(r.get("metricas_ok") or 0),
                "metricas_warn": m_warn,
                "metricas_bad": m_bad,
                "metricas_fail": m_bad,
                "total_metricas": int(r.get("total_metricas") or 100),
                "dimensoes": dims,
                "alavancas": alav,
                "pior_dimensao": min(dims, key=lambda x: x.get("nota_pct", 0)) if dims else None,
                "calculado_em": float(r.get("calculado_em") or 0.0),
            }
    except Exception:
        pass

    def _pack(aid: str, raw: dict, sol: float | None, del_pct: float | None, n2_sol: float | None,
              n2_pend: int, n2_tot: int, n2_ok: int, resumo_curto: str) -> dict:
        meta = PANTEAO[aid]
        est = raw.get("estado") or {}
        av = raw.get("ao_vivo") or {}
        ficha_p = armas_por_ag.get(aid) or {}
        mod_atual = av.get("model") or ficha_p.get("modelo") or est.get("modelo") or modelo_titular
        return {
            **meta,
            "etapa": est.get("etapa", "vigiando"),
            "alvo_atual": est.get("alvo_atual", ""),
            "detalhe_atual": est.get("detalhe_atual") or resumo_curto,
            "pausado": bool(est.get("pausado")),
            "worker_ativo": bool(est.get("worker_ativo")),
            "atualizado_em": est.get("atualizado_em") or est.get("ultima_rodada") or est.get("ultima_ronda"),
            "ao_vivo": av,
            "arma_atual": arsenal.descrever_arma(mod_atual),
            "playbook_versao": ficha_p.get("playbook_versao"),
            "playbook_licoes": ficha_p.get("playbook_licoes", 0),
            "diagnostico_arma_md": ficha_p.get("diagnostico_tipo", "ok"),
            "passos": (raw.get("passos") or [])[:6],
            "slos": raw.get("slos") or [],
            "nota_slos_pct": raw.get("nota_slos_pct", 100.0),
            "maturidade": mat_por_ag.get(aid),
            "metricas": {
                "solucao_pct": sol,
                "delegacao_n2_pct": del_pct,
                "solucao_n2_pct": n2_sol,
                "n2_pendentes": n2_pend,
                "n2_concluidas": n2_ok,
                "n2_total": n2_tot,
            },
            "resumo_curto": resumo_curto,
        }

    cm = c_st["metricas"]
    om = o_st["metricas"]
    ae = a_st["eficiencia"]
    hm = h_st["metricas"]
    em = e_st["metricas"]
    hrm = hm_st["metricas"]
    pm = p_st["metricas"]
    arm = ar_st["metricas"]
    mnm = mn_st["metricas"]
    nem = ne_st["metricas"]
    aqm = aq_st["metricas"]
    dmm = dm_st["metricas"]
    jam = ja_st["metricas"]
    crm = cr_st["metricas"]

    agentes = [
        _pack("cerbero", c_st, cm["autocura_cerbero_pct"], cm["delegacao_n2_pct"], cm["solucao_n2_pct"],
              cm["n2_pendentes"], cm["n2_total"], cm["n2_concluidas"],
              f"Saúde fila {cm['saude_fila_pct']}% · RAM {c_st['memoria'].get('livre_gb', 0):.1f} GB"),
        _pack("odisseu", o_st, om["solucao_odisseu_pct"], om["delegacao_n2_pct"], om["solucao_n2_pct"],
              om["n2_pendentes"], om["n2_total"], om["n2_concluidas"],
              f"{om['cards_inspecionados']} cards · {om['ajustados_sozinho']} ajustados"),
        _pack("atlas", a_st, ae["solucao_atlas_pct"], ae["delegacao_n2_pct"], ae["solucao_n2_pct"],
              ae["n2_pendentes"], ae["n2_total"], ae["n2_concluidas"],
              f"{ae['total_ocorrencias']} ocorrências · {a_st['resumo']['erros_aguardando']} aguardando"),
        _pack("hestia", h_st, hm["solucao_pct"], hm["delegacao_n2_pct"], hm["solucao_n2_pct"],
              hm["n2_pendentes"], hm["n2_total"], hm["n2_concluidas"],
              f"SSD {h_st['saude'].get('ssd_livre_gb', 0):.1f} GB · PG {h_st['saude'].get('pg_total_mb', 0):.0f} MB"),
        _pack("egide", e_st, em["solucao_pct"], em["delegacao_n2_pct"], em["solucao_n2_pct"],
              em["n2_pendentes"], em["n2_total"], em["n2_concluidas"],
              f"Postura {e_st['saude'].get('postura_pct', 100)}% · {e_st['saude'].get('portas_publicas', 0)} portas pub."),
        _pack("hermes", hm_st, hrm["solucao_pct"], hrm["delegacao_n2_pct"], hrm["solucao_n2_pct"],
              hrm["n2_pendentes"], hrm["n2_total"], hrm["n2_concluidas"],
              f"Outbox {hm_st['saude'].get('wa_pendentes', 0)} pend · {hm_st['saude'].get('apps_online', 0)}/{hm_st['saude'].get('apps_total', 0)} apps"),
        _pack("prometeu", p_st, pm["solucao_pct"], pm["delegacao_n2_pct"], pm["solucao_n2_pct"],
              pm["n2_pendentes"], pm["n2_total"], pm["n2_concluidas"],
              f"Titular: {(p_st['saude'].get('escolha_atual') or {}).get('modelo_guardioes') or p_st['saude'].get('recomendado_guardiao') or '-'} · {p_st['saude'].get('modelos_quarentena', 0)} quarentena"),
        _pack("argos", ar_st, arm["solucao_pct"], arm["delegacao_n2_pct"], arm["solucao_n2_pct"],
              arm["n2_pendentes"], arm["n2_total"], arm["n2_concluidas"],
              f"{ar_st['saude'].get('apps_online', 0)}/{ar_st['saude'].get('apps_monitoradas', 0)} apps online · {len(ar_st['saude'].get('apps_paradas') or [])} paradas"),
        _pack("mnemosine", mn_st, mnm["solucao_pct"], mnm["delegacao_n2_pct"], mnm["solucao_n2_pct"],
              mnm["n2_pendentes"], mnm["n2_total"], mnm["n2_concluidas"],
              f"OM {'online' if mn_st['saude'].get('om_online') else 'offline'} · {mn_st['saude'].get('apps_sincronizadas', 0)}/{mn_st['saude'].get('apps_total', 0)} sync"),
        _pack("nemesis", ne_st, nem["solucao_pct"], nem["delegacao_n2_pct"], nem["solucao_n2_pct"],
              nem["n2_pendentes"], nem["n2_total"], nem["n2_concluidas"],
              f"{ne_st['saude'].get('total_24h', 0)} eventos 24h · erro {ne_st['saude'].get('taxa_erro_24h_pct', 0)}%"),
        _pack("arquimedes", aq_st, aqm["solucao_pct"], aqm["delegacao_n2_pct"], aqm["solucao_n2_pct"],
              aqm["n2_pendentes"], aqm["n2_total"], aqm["n2_concluidas"],
              f"Arquitetura {aq_st['saude'].get('score_arquitetura_pct', 0)}% · {aq_st['saude'].get('saudaveis', 0)}/{aq_st['saude'].get('total_pilares', 8)} pilares verdes"),
        _pack("demeter", dm_st, dmm["solucao_pct"], dmm["delegacao_n2_pct"], dmm["solucao_n2_pct"],
              dmm["n2_pendentes"], dmm["n2_total"], dmm["n2_concluidas"],
              f"{dm_st['saude'].get('total_bancos', 0)} bancos ({dm_st['saude'].get('total_mb', 0):.0f} MB) · saúde {dm_st['saude'].get('score_bancos_pct', 0)}%"),
        _pack("jano", ja_st, jam["solucao_pct"], jam["delegacao_n2_pct"], jam["solucao_n2_pct"],
              jam["n2_pendentes"], jam["n2_total"], jam["n2_concluidas"],
              f"{'ligado' if ja_st['saude']['ligado'] else 'desligado'} · prod {ja_st['saude']['prod_commit']} · {ja_st['saude']['fila']} na fila"),
        _pack("caronte", cr_st, crm["solucao_pct"], crm["delegacao_n2_pct"], crm["solucao_n2_pct"],
              crm["n2_pendentes"], crm["n2_total"], crm["n2_concluidas"],
              f"{cr_st['saude']['abertos']} abertos · {cr_st['saude']['margem']} na margem sem moeda"),
    ]

    todas_del = atlas.listar_delegacoes(limit=60)
    tot_n2 = len(todas_del)
    tot_n2_ok = sum(1 for x in todas_del if x.get("status") == "concluida")
    tot_n2_pend = sum(1 for x in todas_del if x.get("status") in ("pendente", "em_andamento"))

    # Sócrates avalia o snapshot já coletado (evita recursão infinita!)
    snap_parcial = {
        "agentes": agentes,
        "semideuses": semideuses_lista,
        "resumo_global": {"delegacoes_pendentes": tot_n2_pend},
    }
    so_st = socrates.estado_completo(pan=snap_parcial)
    som = so_st["metricas"]
    agentes.append(
        _pack("socrates", so_st, som["solucao_pct"], som["delegacao_n2_pct"], som["solucao_n2_pct"],
              som["n2_pendentes"], som["n2_total"], som["n2_concluidas"],
              f"Ciclo #{so_st.get('ciclos', 0)} · {so_st['saude'].get('bons', 0)}/{so_st['saude'].get('total_kpis', 0)} KPIs BOM · {so_st['saude'].get('ruins', 0)} RUIM")
    )

    semideuses_met = semideuses.metricas_controle()
    mapa_arq = aq_st.get("mapa") or {}

    feed_raw = db.query(
        "SELECT agente, tipo, app, alvo, severidade, detalhe, acao_tomada, status, atualizado_em "
        "FROM panteao_acoes ORDER BY atualizado_em DESC LIMIT 20"
    )
    cerb_raw = db.query(
        "SELECT 'cerbero' AS agente, tipo, app, alvo, severidade, detalhe, acao_tomada, status, criado_em AS atualizado_em "
        "FROM cerbero_acoes ORDER BY criado_em DESC LIMIT 10"
    )
    feed_autonomo = sorted(
        list(feed_raw) + list(cerb_raw),
        key=lambda x: float(x.get("atualizado_em") or 0),
        reverse=True,
    )[:25]

    return {
        "timestamp": time.time(),
        "agentes": agentes,
        "semideuses": semideuses_lista,
        "arsenal": armas_inv,
        "n2_offline": mapa_arq.get("n2_offline") or arquimedes.status_n2_offline(),
        "feed_autonomo": feed_autonomo,
        "delegacoes": todas_del,
        "resumo_global": {
            "total_agentes": len(agentes),
            "total_semideuses": len(semideuses_lista),
            "nota_slos_global_pct": round(sum(float(a.get("nota_slos_pct") or 0) for a in agentes) / max(1, len(agentes)), 1),
            "score_arquitetura_pct": mapa_arq.get("score_arquitetura_pct", 0.0),
            "milagres_total": semideuses_met["milagres_total"],
            "ativos": sum(1 for a in agentes if not a["pausado"]),
            "delegacoes_pendentes": tot_n2_pend,
            "delegacoes_concluidas": tot_n2_ok,
            "delegacoes_total": tot_n2,
            "solucao_n2_global_pct": round(tot_n2_ok / tot_n2 * 100, 1) if tot_n2 else None,
            "maturidade_agentes_media_pct": round(sum(float(x["nota_pct"]) for x in mat_por_ag.values()) / len(mat_por_ag), 1) if mat_por_ag else None,
            "maturidade_olimpo": mat_por_ag.get("olimpo"),
        },
    }
