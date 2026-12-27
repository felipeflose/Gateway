"""Banco do Gateway: PostgreSQL (banco `gateway_db`) em produção; SQLite só nos testes.

Migração pedida pelo Felipe em 29/11/2026 ("migra"): antes era só SQLite (`data/gateway.db`), separado do resto.
Agora o estado do Gateway (apps, auditoria, fila, WhatsApp, fichas) fica no PostgreSQL 16 do Mac, junto dos outros
bancos (falador_db, openmetadata_db), e dá para consultar e catalogar.

- Produção: `GATEWAY_DB_URL` no .env (ex.: postgresql://felipeflose@localhost:5432/gateway_db).
- Sem `GATEWAY_DB_URL` (ou nos testes, via `set_db_path`): SQLite, como antes.
- O SQL do resto do Gateway continua escrito num dialeto só (`?`, `INSERT OR IGNORE/REPLACE`); aqui ele é traduzido
  para o PostgreSQL. Uma conexão por thread, autocommit, reconecta sozinho se o PostgreSQL reiniciar.
- O arquivo SQLite antigo fica guardado como cópia (não é mais escrito).
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Iterable

from . import config

_local = threading.local()
_db_path: Path = config.DB_PATH
_pg_url: str = os.environ.get("GATEWAY_DB_URL") or config.env("GATEWAY_DB_URL", "") or ""

SCHEMA = """
CREATE TABLE IF NOT EXISTS apps (
    name TEXT PRIMARY KEY,
    manifest TEXT NOT NULL,
    token_hash TEXT,
    status TEXT NOT NULL DEFAULT 'active',      -- active | blocked | removida | sistema
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    catalog_synced INTEGER NOT NULL DEFAULT 0,
    catalog_error TEXT
);
-- quem é "app" mas não é app registrada: o próprio Gateway (filas internas) e o admin. App apagada vira 'removida'
-- (a linha fica, para o histórico dela continuar ligado).
INSERT INTO apps(name, manifest, status, created_at, updated_at)
    SELECT 'gateway', '{}', 'sistema', 0, 0 WHERE NOT EXISTS (SELECT 1 FROM apps WHERE name = 'gateway');
INSERT INTO apps(name, manifest, status, created_at, updated_at)
    SELECT 'admin', '{}', 'sistema', 0, 0 WHERE NOT EXISTS (SELECT 1 FROM apps WHERE name = 'admin');
CREATE TABLE IF NOT EXISTS modelos (
    nome TEXT PRIMARY KEY,         -- nome:tag do modelo (Ollama ou Whisper), pai de todo lugar que cita modelo
    visto_em REAL
);
CREATE TABLE IF NOT EXISTS claude_sessoes (
    sessao TEXT PRIMARY KEY,       -- sessão do Claude Code (gateway/conversas.py)
    projeto TEXT, arquivo TEXT, inicio TEXT, fim TEXT
);
CREATE TABLE IF NOT EXISTS modelo_reservas (
    id TEXT PRIMARY KEY,           -- app segura um modelo no disco por um tempo (gateway/disco.py, 03/12/2026)
    app TEXT NOT NULL, model TEXT NOT NULL, motivo TEXT,
    criada_em REAL, ate REAL, fim REAL
);
CREATE TABLE IF NOT EXISTS disco_guardados (
    id TEXT PRIMARY KEY,           -- pasta guardada no Drive pelo agente do disco (gateway/disco.py)
    pasta TEXT NOT NULL, arquivo TEXT NOT NULL, status TEXT NOT NULL,
    gb REAL, arquivos INTEGER, erro TEXT, guardado_em REAL, restaurado_em REAL
);
CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    module TEXT NOT NULL,          -- core | ai | catalog | whatsapp | procs
    direction TEXT,                -- in | out | admin
    app TEXT,
    action TEXT NOT NULL,
    target TEXT,                   -- chat jid, modelo, fqn, label...
    ref TEXT,                      -- message_id, task_id...
    kind TEXT,                     -- tipo de mensagem / categoria
    bytes INTEGER,
    status TEXT,
    error TEXT,
    latency_ms INTEGER
);
CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_events(ts);
CREATE INDEX IF NOT EXISTS idx_audit_app ON audit_events(app, ts);
CREATE INDEX IF NOT EXISTS idx_audit_module_ts ON audit_events(module, ts);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS idempotency (
    app TEXT NOT NULL, client_ref TEXT NOT NULL, result TEXT NOT NULL, ts REAL NOT NULL,
    PRIMARY KEY (app, client_ref)
);
CREATE TABLE IF NOT EXISTS wa_sent_ids (message_id TEXT PRIMARY KEY, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS wa_seen_ids (message_id TEXT PRIMARY KEY, ts REAL NOT NULL);
CREATE TABLE IF NOT EXISTS wa_unrouted_daily (day TEXT, chat_jid TEXT, n INTEGER, PRIMARY KEY (day, chat_jid));
CREATE TABLE IF NOT EXISTS wa_default_target (app TEXT PRIMARY KEY, jid TEXT, name TEXT);
CREATE TABLE IF NOT EXISTS webhook_queue (
    event_id TEXT PRIMARY KEY,
    app TEXT NOT NULL,
    url TEXT NOT NULL,
    body TEXT,                     -- apagado após entrega
    message_id TEXT,
    chat_jid TEXT,
    status TEXT NOT NULL,          -- pending | delivered | dead | dropped
    attempts INTEGER NOT NULL DEFAULT 0,
    next_at REAL NOT NULL,
    last_error TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_wh_next ON webhook_queue(status, next_at);
CREATE TABLE IF NOT EXISTS wa_media_cache (
    message_id TEXT PRIMARY KEY, chat_jid TEXT NOT NULL, raw TEXT NOT NULL, ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_tasks (
    task_id TEXT PRIMARY KEY,
    app TEXT, category TEXT, title TEXT, model TEXT, kind TEXT,
    priority INTEGER, status TEXT, error TEXT,
    created_at REAL, started_at REAL, finished_at REAL, duration_s REAL,
    prompt_chars INTEGER, eval_count INTEGER, prompt_eval_count INTEGER
);
CREATE INDEX IF NOT EXISTS idx_ai_tasks_created ON ai_tasks(created_at);
CREATE INDEX IF NOT EXISTS idx_ai_tasks_status ON ai_tasks(status);
CREATE TABLE IF NOT EXISTS claude_conversas (
    chave TEXT PRIMARY KEY, sessao TEXT, projeto TEXT, arquivo TEXT, linha INTEGER, tipo TEXT, papel TEXT, ts TEXT,
    texto TEXT, bruto TEXT, gravado_em REAL
);
CREATE INDEX IF NOT EXISTS idx_claude_conversas_sessao ON claude_conversas(sessao, ts);
CREATE TABLE IF NOT EXISTS ai_task_io (
    task_id TEXT PRIMARY KEY, payload TEXT, meta TEXT, auto_lifecycle INTEGER, result TEXT, gravado_em REAL
);
CREATE TABLE IF NOT EXISTS ai_pins (app TEXT NOT NULL, model TEXT NOT NULL, reason TEXT, ts REAL NOT NULL,
    PRIMARY KEY (app, model));
CREATE TABLE IF NOT EXISTS ai_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, app TEXT NOT NULL, provider TEXT NOT NULL,
    model TEXT, permit_id TEXT, input_tokens INTEGER, output_tokens INTEGER, cost_usd REAL, status TEXT
);
CREATE TABLE IF NOT EXISTS model_cards (
    model TEXT PRIMARY KEY,
    card TEXT NOT NULL,            -- JSON com a ficha técnica (gateway/model_cards.py)
    aptidao TEXT NOT NULL,         -- liberado | barrado
    motivo TEXT,
    versao_bateria INTEGER NOT NULL,
    digest TEXT,                   -- digest do modelo no Ollama: mudou, refaz a ficha
    medido_em REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS garimpo (
    model TEXT PRIMARY KEY,        -- nome:tag da biblioteca do Ollama (gateway/garimpo.py)
    nome TEXT, tamanho_gb REAL, prioridade INTEGER,
    status TEXT NOT NULL,          -- novo | baixando | mantido | apagado | erro | grande_demais
    motivo TEXT, aptidao TEXT, tipo TEXT, notas TEXT,
    visto_em REAL, atualizado REAL
);
CREATE TABLE IF NOT EXISTS provas_esteira (
    combo TEXT PRIMARY KEY,        -- "escritor + corretor"
    resultado TEXT NOT NULL,       -- JSON: acertos nas tarefas difíceis, correções usadas (gateway/provas_codigo.py)
    versao INTEGER NOT NULL,
    medido_em REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS provas_codigo (
    model TEXT PRIMARY KEY,
    resultado TEXT NOT NULL,       -- JSON: notas por qualidade + cada tarefa (gateway/provas_codigo.py)
    versao INTEGER NOT NULL,
    medido_em REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS wa_outbox (
    envio_id TEXT PRIMARY KEY,     -- fila de saída do WhatsApp (gateway/whatsapp.py, 02/12/2026)
    app TEXT NOT NULL,
    kind TEXT NOT NULL,            -- text | video | document
    body TEXT NOT NULL,            -- JSON do pedido original
    client_ref TEXT,
    status TEXT NOT NULL,          -- pendente | enviado | incerto | morto
    attempts INTEGER NOT NULL DEFAULT 0,
    next_at REAL NOT NULL,
    last_error TEXT,
    message_id TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_wa_outbox_due ON wa_outbox(status, next_at);
CREATE TABLE IF NOT EXISTS atlas_ocorrencias (
    erro_id TEXT PRIMARY KEY,
    tipo TEXT NOT NULL,            -- execucao_falha | seguranca | demanda_incompleta | demanda_pulada | auditoria | parte_falha | saude
    app TEXT,
    alvo TEXT NOT NULL,
    severidade TEXT NOT NULL,      -- critica | alta | media | baixa
    resumo TEXT NOT NULL,
    causa_raiz TEXT,
    acao_tomada TEXT,
    melhoria TEXT,
    modelo TEXT,
    task_id TEXT,
    status TEXT NOT NULL,          -- pendente | tratado | autocura | resolvido | erro
    tentativas INTEGER NOT NULL DEFAULT 1,
    criado_em REAL NOT NULL,
    atualizado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_atlas_status ON atlas_ocorrencias(status, atualizado_em);
CREATE TABLE IF NOT EXISTS atlas_delegacoes (
    delegacao_id TEXT PRIMARY KEY,
    erro_id TEXT,
    app TEXT,
    origem TEXT NOT NULL DEFAULT 'atlas', -- atlas | cerbero
    alvo TEXT NOT NULL,
    prioridade TEXT NOT NULL,      -- critica | alta | media | baixa
    titulo TEXT NOT NULL,
    contexto TEXT,
    acao_pedida TEXT NOT NULL,
    arquivos_sugeridos TEXT,
    status TEXT NOT NULL,          -- pendente | em_andamento | concluida | rejeitada
    resolucao TEXT,
    criado_em REAL NOT NULL,
    atualizado_em REAL NOT NULL,
    concluido_em REAL
);
CREATE INDEX IF NOT EXISTS idx_atlas_del_status ON atlas_delegacoes(status, atualizado_em);
CREATE TABLE IF NOT EXISTS cerbero_acoes (
    acao_id TEXT PRIMARY KEY,
    tipo TEXT NOT NULL,            -- destravar_fila | zumbi_tarefa | zumbi_processo | liberar_ram | reserva_expirada | tarefa_travada | diagnostico_ia
    app TEXT,
    alvo TEXT NOT NULL,
    severidade TEXT NOT NULL,      -- critica | alta | media | baixa
    detalhe TEXT NOT NULL,
    acao_tomada TEXT NOT NULL,
    ram_liberada_gb REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL,          -- autocura | delegado | erro | info
    criado_em REAL NOT NULL,
    atualizado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cerbero_ts ON cerbero_acoes(atualizado_em);
CREATE TABLE IF NOT EXISTS odisseu_cards (
    card_key TEXT PRIMARY KEY,
    app TEXT,
    titulo TEXT,
    nota_antes INTEGER NOT NULL DEFAULT 0,
    nota_depois INTEGER NOT NULL DEFAULT 0,
    problemas TEXT,
    status TEXT NOT NULL,          -- aprovado | ajustado | delegado | erro
    resumo_acao TEXT,
    modelo TEXT,
    task_id TEXT,
    delegacao_id TEXT,
    tentativas INTEGER NOT NULL DEFAULT 1,
    criado_em REAL NOT NULL,
    atualizado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_odisseu_status ON odisseu_cards(status, atualizado_em);
CREATE TABLE IF NOT EXISTS panteao_acoes (
    acao_id TEXT PRIMARY KEY,
    agente TEXT NOT NULL,          -- hestia | egide | hermes | prometeu
    tipo TEXT NOT NULL,
    app TEXT,
    alvo TEXT NOT NULL,
    severidade TEXT NOT NULL,      -- critica | alta | media | baixa
    detalhe TEXT NOT NULL,
    acao_tomada TEXT NOT NULL,
    modelo TEXT,
    task_id TEXT,
    delegacao_id TEXT,
    status TEXT NOT NULL,          -- autocura | tratado | delegado | erro | info
    criado_em REAL NOT NULL,
    atualizado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_panteao_agente ON panteao_acoes(agente, atualizado_em);
CREATE TABLE IF NOT EXISTS semideuses_chat (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app TEXT NOT NULL,
    semideus TEXT NOT NULL,
    papel TEXT NOT NULL,           -- user | assistant
    conteudo TEXT NOT NULL,
    rascunho_json TEXT,
    modelo TEXT,
    task_id TEXT,
    criado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_semi_chat_app ON semideuses_chat(app, id);
CREATE TABLE IF NOT EXISTS semideuses_milagres (
    milagre_id TEXT PRIMARY KEY,
    app TEXT NOT NULL,
    semideus TEXT NOT NULL,
    card_key TEXT NOT NULL,
    titulo TEXT NOT NULL,
    descricao TEXT NOT NULL,
    nota_odisseu INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,          -- enviado_jira | em_esteira | concluido | falhou
    criado_em REAL NOT NULL,
    atualizado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_semi_milagres_app ON semideuses_milagres(app, atualizado_em);
CREATE TABLE IF NOT EXISTS olimpo_conversas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    canal TEXT NOT NULL DEFAULT 'painel',   -- painel | openbot | api
    papel TEXT NOT NULL,                    -- user | assistant
    conteudo TEXT NOT NULL,
    acao_executada TEXT,
    destino TEXT,
    modelo TEXT,
    task_id TEXT,
    criado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_olimpo_conv_id ON olimpo_conversas(id);
CREATE TABLE IF NOT EXISTS prometeu_provas (
    model TEXT NOT NULL,
    funcao TEXT NOT NULL,               -- triagem_json | codigo_patch | sdd_spec | sql_dados | devsecops
    nota_pct REAL NOT NULL,
    acertos INTEGER NOT NULL DEFAULT 0,
    total INTEGER NOT NULL DEFAULT 0,
    latencia_s REAL NOT NULL DEFAULT 0,
    json_ok_pct REAL NOT NULL DEFAULT 0,
    playbook_versao TEXT,
    detalhes TEXT,
    medido_em REAL NOT NULL,
    PRIMARY KEY (model, funcao)
);
CREATE INDEX IF NOT EXISTS idx_prometeu_provas_funcao ON prometeu_provas(funcao, nota_pct DESC);
CREATE TABLE IF NOT EXISTS socrates_interrogatorios (
    interrogatorio_id TEXT PRIMARY KEY,
    ciclo INTEGER NOT NULL DEFAULT 1,
    kpi_id TEXT NOT NULL,
    kpi_nome TEXT NOT NULL,
    alvo_agente TEXT NOT NULL,
    app TEXT,
    valor_atual TEXT,
    meta TEXT,
    veredito TEXT NOT NULL,             -- BOM | ATENCAO | RUIM
    pergunta_socrates TEXT NOT NULL,
    resposta_olimpo TEXT,
    acao_n1 TEXT,
    cobranca_n2 TEXT,
    delegacao_id TEXT,
    status TEXT NOT NULL DEFAULT 'aberto', -- resolvido_n1 | cobrado_n2 | em_ajuste | bom
    modelo TEXT,
    criado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_socrates_criado ON socrates_interrogatorios(criado_em DESC);

-- Maturidade 0..5 dos Semideuses baseada em 100 métricas reais (10 dimensões x 10 métricas)
CREATE TABLE IF NOT EXISTS semideus_maturidade (
    app TEXT PRIMARY KEY,
    nivel_int INTEGER NOT NULL,            -- 0..5
    nivel_float REAL NOT NULL,             -- 0.00..5.00
    nota_pct REAL NOT NULL,                -- 0.0..100.0
    metricas_ok INTEGER NOT NULL,
    total_metricas INTEGER NOT NULL DEFAULT 100,
    dimensoes_json TEXT NOT NULL,
    metricas_json TEXT NOT NULL,
    alavancas_json TEXT NOT NULL,
    calculado_em REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS semideus_maturidade_hist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    app TEXT NOT NULL,
    nivel_int INTEGER NOT NULL,
    nivel_float REAL NOT NULL,
    nota_pct REAL NOT NULL,
    metricas_ok INTEGER NOT NULL,
    calculado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_semideus_mat_hist_app ON semideus_maturidade_hist(app, calculado_em DESC);

-- Maturidade 0..5 dos 14 Agentes do Gateway baseada em 100 métricas exclusivas por agente
CREATE TABLE IF NOT EXISTS agente_maturidade (
    agente TEXT PRIMARY KEY,
    nivel_int INTEGER NOT NULL,
    nivel_float REAL NOT NULL,
    nota_pct REAL NOT NULL,
    metricas_ok INTEGER NOT NULL,
    total_metricas INTEGER NOT NULL DEFAULT 100,
    dimensoes_json TEXT NOT NULL,
    metricas_json TEXT NOT NULL,
    alavancas_json TEXT NOT NULL,
    calculado_em REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS agente_maturidade_hist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agente TEXT NOT NULL,
    nivel_int INTEGER NOT NULL,
    nivel_float REAL NOT NULL,
    nota_pct REAL NOT NULL,
    metricas_ok INTEGER NOT NULL,
    calculado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agente_mat_hist_ag ON agente_maturidade_hist(agente, calculado_em DESC);

-- 🌋 Tártaro: repositório completo de erros, modelos banidos, maturidade (700 métricas) e escalonamentos N3 (exclusivo N2 agy -> claude-code)
CREATE TABLE IF NOT EXISTS tartaro_erros (
    erro_id TEXT PRIMARY KEY,
    fingerprint TEXT NOT NULL,
    origem TEXT NOT NULL,              -- ai_queue | panteao | atlas | cerbero | odisseu | semideus | audit | webhook | wa_outbox | sdlc | enxoval | manual
    agente TEXT,                       -- guardião, semideus, olimpo ou executor
    app TEXT,
    modelo TEXT,
    task_id TEXT,
    delegacao_id TEXT,
    categoria_erro TEXT NOT NULL,      -- timeout | ram_oom | ssd_disco | modelo_incompativel_400 | download_modelo | json_invalido | loop_repeticao | contexto_estouro | gateway_reinicio | rede_http | auth_permissao | codigo_teste | git_worktree | escalonamento_bloqueado | desconhecido
    severidade TEXT NOT NULL,          -- critica | alta | media | baixa
    motivo TEXT NOT NULL,
    erro_bruto TEXT,
    acao_origem TEXT,
    prompt_chars INTEGER,
    num_ctx INTEGER,
    duracao_s REAL,
    ram_livre_gb REAL,
    swap_gb REAL,
    ssd_livre_gb REAL,
    playbook_versao TEXT,
    contexto_json TEXT,
    ocorrencias INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'aberto',      -- aberto | mitigado_n1 | delegado_n2 | escalado_n3 | resolvido
    nivel_atual TEXT NOT NULL DEFAULT 'N1',     -- N1 | N2 | N3
    criado_em REAL NOT NULL,
    atualizado_em REAL NOT NULL,
    resolvido_em REAL,
    solicitante TEXT,
    explicacao TEXT
);
CREATE INDEX IF NOT EXISTS idx_tartaro_erros_atualizado ON tartaro_erros(atualizado_em DESC);
CREATE INDEX IF NOT EXISTS idx_tartaro_erros_modelo ON tartaro_erros(modelo);
CREATE INDEX IF NOT EXISTS idx_tartaro_erros_agente ON tartaro_erros(agente);
CREATE INDEX IF NOT EXISTS idx_tartaro_erros_cat ON tartaro_erros(categoria_erro);
CREATE INDEX IF NOT EXISTS idx_tartaro_erros_fp ON tartaro_erros(fingerprint);

CREATE TABLE IF NOT EXISTS tartaro_modelos (
    model TEXT PRIMARY KEY,
    status TEXT NOT NULL,              -- banido | observacao | reabilitado
    motivo TEXT NOT NULL,
    categoria_principal TEXT,
    agente_afetado TEXT,
    falhas_24h INTEGER NOT NULL DEFAULT 0,
    timeouts_24h INTEGER NOT NULL DEFAULT 0,
    taxa_ok_7d REAL NOT NULL DEFAULT 100.0,
    erros_comuns_json TEXT,
    banido_em REAL NOT NULL,
    atualizado_em REAL NOT NULL,
    reabilitado_em REAL
);

CREATE TABLE IF NOT EXISTS tartaro_maturidade (
    escopo TEXT PRIMARY KEY,
    nivel_int INTEGER NOT NULL,
    nivel_float REAL NOT NULL,
    nota_pct REAL NOT NULL,
    metricas_ok INTEGER NOT NULL,
    total_metricas INTEGER NOT NULL DEFAULT 700,
    dominios_json TEXT NOT NULL,
    dimensoes_json TEXT NOT NULL,
    metricas_json TEXT NOT NULL,
    alavancas_json TEXT NOT NULL,
    calculado_em REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS tartaro_maturidade_hist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    escopo TEXT NOT NULL,
    nivel_int INTEGER NOT NULL,
    nivel_float REAL NOT NULL,
    nota_pct REAL NOT NULL,
    metricas_ok INTEGER NOT NULL,
    calculado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tartaro_mat_hist ON tartaro_maturidade_hist(escopo, calculado_em DESC);

-- Métricas de resultado (22/12/2026): o que o sistema entrega, quanto custa e o que acontece quando estoura
CREATE TABLE IF NOT EXISTS resultado_coletas (
    chave TEXT NOT NULL,                        -- o que foi medido, ex.: tokens_pagos:falador
    ts REAL NOT NULL,
    valor REAL NOT NULL,
    detalhe TEXT,
    PRIMARY KEY (chave, ts)
);

CREATE TABLE IF NOT EXISTS resultado_episodios (
    episodio_id TEXT PRIMARY KEY,
    metrica TEXT NOT NULL,
    app TEXT,
    guardiao TEXT NOT NULL,
    consequencia TEXT NOT NULL,                 -- tartaro | delegacao | bloqueio
    acao TEXT,                                  -- ação bloqueada, quando a consequência é bloqueio
    semaforo TEXT NOT NULL,                     -- amarelo | vermelho
    valor REAL,
    texto TEXT NOT NULL,
    erro_id TEXT,
    delegacao_id TEXT,
    aberto_em REAL NOT NULL,
    visto_em REAL NOT NULL,
    fechado_em REAL
);
CREATE INDEX IF NOT EXISTS idx_resultado_ep_aberto ON resultado_episodios(metrica, fechado_em);

CREATE TABLE IF NOT EXISTS memoria_leituras (
    ts REAL PRIMARY KEY,
    nivel INTEGER NOT NULL,
    livre_gb REAL NOT NULL,
    swap_gb REAL NOT NULL,
    wired_gb REAL NOT NULL,
    disco_gb REAL,
    modelo TEXT,
    programas TEXT NOT NULL,
    temp_c REAL
);

CREATE TABLE IF NOT EXISTS memoria_decisoes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    quem TEXT NOT NULL,                         -- regra | claude
    regra TEXT NOT NULL,
    acao TEXT NOT NULL,
    porque TEXT NOT NULL,
    resultado TEXT NOT NULL,
    antes TEXT NOT NULL,
    depois TEXT,
    ajudou INTEGER,
    ref TEXT                                    -- task_id freada (só referência: a tarefa pode sair do banco)
);
CREATE INDEX IF NOT EXISTS idx_memoria_decisoes_ts ON memoria_decisoes(ts);

CREATE TABLE IF NOT EXISTS n3_escalonamentos (
    escalonamento_id TEXT PRIMARY KEY,
    delegacao_id TEXT NOT NULL,
    erro_id TEXT,
    solicitante_nivel TEXT NOT NULL,            -- sempre N2
    solicitante_executor TEXT NOT NULL,         -- sempre agy
    destino_executor TEXT NOT NULL DEFAULT 'claude-code',
    agente_origem TEXT NOT NULL,
    n2_parceiro TEXT NOT NULL,
    app TEXT,
    titulo TEXT NOT NULL,
    motivo_escalonamento TEXT NOT NULL,
    tentativas_n2 TEXT NOT NULL,
    dossie_erro TEXT,
    status TEXT NOT NULL DEFAULT 'pendente',    -- pendente | em_andamento | concluido | rejeitado
    resolucao_n3 TEXT,
    criado_em REAL NOT NULL,
    atualizado_em REAL NOT NULL,
    concluido_em REAL
);
CREATE INDEX IF NOT EXISTS idx_n3_esc_status ON n3_escalonamentos(status, atualizado_em DESC);

CREATE TABLE IF NOT EXISTS hercules_trabalhos (
    trabalho_id TEXT PRIMARY KEY,
    categoria TEXT NOT NULL,
    origem TEXT NOT NULL,
    agente TEXT NOT NULL,
    status TEXT NOT NULL,
    pontos REAL,
    ocorr_antes REAL,
    taxa_antes REAL,
    global_antes REAL,
    taxa_global REAL,
    ocorr_depois REAL,
    global_depois REAL,
    dossie TEXT,
    resumo TEXT,
    arquivos TEXT,
    linhas INTEGER,
    ramo TEXT,
    commit_sha TEXT,
    testes_antes TEXT,
    testes_depois TEXT,
    custo_usd REAL,
    erro TEXT,
    criado_em REAL NOT NULL,
    aplicado_em REAL,
    avaliado_em REAL,
    motor TEXT,
    tentativas TEXT
);

CREATE TABLE IF NOT EXISTS iolau_acoes (
    iolau_id TEXT PRIMARY KEY,
    tipo TEXT NOT NULL,
    trabalho_id TEXT,
    erro_id TEXT,
    motor TEXT,
    modelo TEXT,
    status TEXT NOT NULL,
    resumo TEXT,
    arquivos TEXT,
    commit_sha TEXT,
    erro TEXT,
    criado_em REAL NOT NULL,
    terminado_em REAL
);
CREATE INDEX IF NOT EXISTS idx_iolau_acoes_criado ON iolau_acoes(criado_em DESC);

CREATE TABLE IF NOT EXISTS curas_manuais (
    cura_id TEXT PRIMARY KEY,
    agente TEXT NOT NULL,
    status TEXT NOT NULL,
    diagnostico TEXT,
    confirmacao TEXT,
    resumo TEXT,
    fora_do_manual TEXT,
    versao_antes TEXT,
    versao_depois TEXT,
    manual_antes TEXT,
    manual_depois TEXT,
    pontos_antes REAL,
    pontos_depois REAL,
    erro TEXT,
    etapa_erro TEXT,
    motor TEXT,
    criado_em REAL NOT NULL,
    avaliado_em REAL
);

CREATE TABLE IF NOT EXISTS omega_maturidade (
    escopo TEXT PRIMARY KEY,
    nivel_int INTEGER NOT NULL,
    nivel_float REAL NOT NULL,
    nota_pct REAL NOT NULL,
    total_entidades INTEGER NOT NULL,
    total_metricas INTEGER NOT NULL,
    metricas_ok INTEGER NOT NULL,
    agentes_conformes INTEGER NOT NULL,
    pilares_json TEXT NOT NULL,
    ranking_json TEXT NOT NULL,
    alavancas_json TEXT NOT NULL,
    grafo_json TEXT NOT NULL,
    calculado_em REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS omega_maturidade_hist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    escopo TEXT NOT NULL,
    nivel_int INTEGER NOT NULL,
    nivel_float REAL NOT NULL,
    nota_pct REAL NOT NULL,
    total_entidades INTEGER NOT NULL,
    total_metricas INTEGER NOT NULL,
    metricas_ok INTEGER NOT NULL,
    calculado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_omega_mat_hist ON omega_maturidade_hist(escopo, calculado_em DESC);

CREATE TABLE IF NOT EXISTS omega_agentes_registro (
    entidade_id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    icone TEXT NOT NULL,
    pilar TEXT NOT NULL,
    categoria TEXT NOT NULL,
    criticidade REAL NOT NULL,
    prefixo TEXT NOT NULL,
    tab TEXT NOT NULL DEFAULT 'omega',
    origem TEXT NOT NULL,
    dependencias_json TEXT NOT NULL DEFAULT '[]',
    auto_registrado INTEGER NOT NULL DEFAULT 0,
    criado_em REAL NOT NULL,
    atualizado_em REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS nemesis_auditoria_metricas (
    auditoria_id TEXT PRIMARY KEY,
    omega_escopo TEXT NOT NULL DEFAULT 'global',
    total_metricas INTEGER NOT NULL,
    verdes_totais INTEGER NOT NULL,
    verdes_confiaveis INTEGER NOT NULL,
    falsos_verdes INTEGER NOT NULL,
    hardcoded_true INTEGER NOT NULL,
    sem_evidencia INTEGER NOT NULL,
    contradicoes INTEGER NOT NULL,
    falsos_vermelhos INTEGER NOT NULL,
    confiabilidade_pct REAL NOT NULL,
    resumo_json TEXT NOT NULL,
    executado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_nemesis_aud_met_ts ON nemesis_auditoria_metricas(executado_em DESC);

CREATE TABLE IF NOT EXISTS nemesis_auditoria_itens (
    item_id TEXT PRIMARY KEY,
    auditoria_id TEXT NOT NULL,
    entidade_id TEXT,
    codigo TEXT NOT NULL,
    nome TEXT NOT NULL,
    status_declarado TEXT NOT NULL,
    veredito TEXT NOT NULL,
    categoria_falha TEXT NOT NULL,
    evidencia TEXT NOT NULL,
    criado_em REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_nemesis_aud_itens ON nemesis_auditoria_itens(auditoria_id, categoria_falha);
"""



# chave de cada tabela, para traduzir INSERT OR REPLACE em ON CONFLICT (...) DO UPDATE no PostgreSQL
PKS = {"apps": ["name"], "kv": ["k"], "idempotency": ["app", "client_ref"], "wa_sent_ids": ["message_id"],
       "wa_seen_ids": ["message_id"], "wa_unrouted_daily": ["day", "chat_jid"], "wa_default_target": ["app"],
       "webhook_queue": ["event_id"], "wa_media_cache": ["message_id"], "ai_tasks": ["task_id"],
       "ai_pins": ["app", "model"], "model_cards": ["model"],
       "provas_codigo": ["model"], "provas_esteira": ["combo"], "garimpo": ["model"],
       "wa_outbox": ["envio_id"], "ai_task_io": ["task_id"], "claude_conversas": ["chave"],
       "modelos": ["nome"], "claude_sessoes": ["sessao"], "disco_guardados": ["id"], "modelo_reservas": ["id"],
       "atlas_ocorrencias": ["erro_id"], "atlas_delegacoes": ["delegacao_id"],
       "cerbero_acoes": ["acao_id"], "odisseu_cards": ["card_key"], "panteao_acoes": ["acao_id"],
       "semideuses_chat": ["id"], "semideuses_milagres": ["milagre_id"], "olimpo_conversas": ["id"],
       "prometeu_provas": ["model", "funcao"], "socrates_interrogatorios": ["interrogatorio_id"],
       "semideus_maturidade": ["app"], "semideus_maturidade_hist": ["id"],
       "agente_maturidade": ["agente"], "agente_maturidade_hist": ["id"],
       "tartaro_erros": ["erro_id"], "tartaro_modelos": ["model"],
       "tartaro_maturidade": ["escopo"], "tartaro_maturidade_hist": ["id"],
       "n3_escalonamentos": ["escalonamento_id"],
       "hercules_trabalhos": ["trabalho_id"], "iolau_acoes": ["iolau_id"],
       "curas_manuais": ["cura_id"],
       "omega_maturidade": ["escopo"], "omega_maturidade_hist": ["id"],
       "omega_agentes_registro": ["entidade_id"],
       "resultado_coletas": ["chave", "ts"], "resultado_episodios": ["episodio_id"],
       "nemesis_auditoria_metricas": ["auditoria_id"], "nemesis_auditoria_itens": ["item_id"]}

# Ligações entre as tabelas (Felipe, 02/12/2026: "todas as tabelas têm que se ligar"). Fonte única:
# banco novo nasce com elas (_com_fks); o PostgreSQL que já existe ganha por _pg_migrar_fks (completa os pais que
# faltam e liga). (tabela, coluna, tabela pai, coluna pai, ON DELETE)
FKS = [
    ("modelo_reservas", "app", "apps", "name", None),
    ("modelo_reservas", "model", "modelos", "nome", None),
    ("audit_events", "app", "apps", "name", None),
    ("idempotency", "app", "apps", "name", None),
    ("wa_default_target", "app", "apps", "name", None),
    ("webhook_queue", "app", "apps", "name", None),
    ("wa_outbox", "app", "apps", "name", None),
    ("ai_usage", "app", "apps", "name", None),
    ("ai_tasks", "app", "apps", "name", None),
    ("ai_tasks", "model", "modelos", "nome", None),
    ("ai_task_io", "task_id", "ai_tasks", "task_id", "CASCADE"),
    ("ai_pins", "app", "apps", "name", None),
    ("ai_pins", "model", "modelos", "nome", None),
    ("garimpo", "model", "modelos", "nome", None),
    ("model_cards", "model", "modelos", "nome", None),
    ("provas_codigo", "model", "modelos", "nome", None),
    ("claude_conversas", "sessao", "claude_sessoes", "sessao", None),
    ("atlas_ocorrencias", "app", "apps", "name", None),
    ("atlas_ocorrencias", "modelo", "modelos", "nome", None),
    ("atlas_delegacoes", "app", "apps", "name", None),
    ("atlas_delegacoes", "erro_id", "atlas_ocorrencias", "erro_id", "SET NULL"),
    ("cerbero_acoes", "app", "apps", "name", None),
    ("memoria_leituras", "modelo", "modelos", "nome", None),
    ("odisseu_cards", "app", "apps", "name", None),
    ("odisseu_cards", "modelo", "modelos", "nome", None),
    ("panteao_acoes", "app", "apps", "name", None),
    ("panteao_acoes", "modelo", "modelos", "nome", None),
    ("semideuses_chat", "app", "apps", "name", None),
    ("semideuses_chat", "modelo", "modelos", "nome", None),
    ("semideuses_milagres", "app", "apps", "name", None),
    ("olimpo_conversas", "modelo", "modelos", "nome", None),
    ("prometeu_provas", "model", "modelos", "nome", None),
    ("socrates_interrogatorios", "app", "apps", "name", None),
    ("socrates_interrogatorios", "modelo", "modelos", "nome", None),
    ("semideus_maturidade", "app", "apps", "name", None),
    ("semideus_maturidade_hist", "app", "apps", "name", None),
    ("agente_maturidade_hist", "agente", "agente_maturidade", "agente", "CASCADE"),
    ("tartaro_erros", "app", "apps", "name", None),
    ("tartaro_erros", "modelo", "modelos", "nome", None),
    ("tartaro_erros", "task_id", "ai_tasks", "task_id", "SET NULL"),
    ("tartaro_erros", "delegacao_id", "atlas_delegacoes", "delegacao_id", "SET NULL"),
    ("tartaro_modelos", "model", "modelos", "nome", None),
    ("tartaro_maturidade_hist", "escopo", "tartaro_maturidade", "escopo", "CASCADE"),
    ("n3_escalonamentos", "delegacao_id", "atlas_delegacoes", "delegacao_id", None),
    ("n3_escalonamentos", "erro_id", "tartaro_erros", "erro_id", "SET NULL"),
    ("n3_escalonamentos", "app", "apps", "name", None),
    ("iolau_acoes", "trabalho_id", "hercules_trabalhos", "trabalho_id", "SET NULL"),
    ("iolau_acoes", "erro_id", "tartaro_erros", "erro_id", "SET NULL"),
    ("iolau_acoes", "modelo", "modelos", "nome", None),
    ("omega_maturidade_hist", "escopo", "omega_maturidade", "escopo", "CASCADE"),
    ("resultado_episodios", "app", "apps", "name", None),
    ("resultado_episodios", "erro_id", "tartaro_erros", "erro_id", "SET NULL"),
    ("resultado_episodios", "delegacao_id", "atlas_delegacoes", "delegacao_id", "SET NULL"),
    ("nemesis_auditoria_metricas", "omega_escopo", "omega_maturidade", "escopo", None),
    ("nemesis_auditoria_itens", "auditoria_id", "nemesis_auditoria_metricas", "auditoria_id", "CASCADE"),
    ("nemesis_auditoria_itens", "entidade_id", "omega_agentes_registro", "entidade_id", "SET NULL"),
]
# como criar o pai que falta (migração): app que sumiu vira 'removida'
_PAI_NOVO = {
    "apps": "INSERT INTO apps(name, manifest, status, created_at, updated_at) SELECT DISTINCT c.{col}, '{{}}', "
            "'removida', 0, 0 FROM {tab} c WHERE c.{col} IS NOT NULL AND NOT EXISTS "
            "(SELECT 1 FROM apps p WHERE p.name = c.{col})",
    "modelos": "INSERT INTO modelos(nome, visto_em) SELECT DISTINCT c.{col}, 0 FROM {tab} c WHERE c.{col} IS NOT NULL "
               "AND NOT EXISTS (SELECT 1 FROM modelos p WHERE p.nome = c.{col})",
    # registro de tarefa sem a tarefa não tem como ganhar pai: sai (ON DELETE CASCADE faria o mesmo)
    "ai_tasks": "DELETE FROM {tab} c WHERE NOT EXISTS (SELECT 1 FROM ai_tasks p WHERE p.task_id = c.{col})",
    "claude_sessoes": "INSERT INTO claude_sessoes(sessao) SELECT DISTINCT c.{col} FROM {tab} c WHERE c.{col} IS NOT NULL "
                      "AND NOT EXISTS (SELECT 1 FROM claude_sessoes p WHERE p.sessao = c.{col})",
    "atlas_ocorrencias": "UPDATE {tab} c SET {col} = NULL WHERE c.{col} IS NOT NULL "
                         "AND NOT EXISTS (SELECT 1 FROM atlas_ocorrencias p WHERE p.erro_id = c.{col})",
    "agente_maturidade": "DELETE FROM {tab} c WHERE NOT EXISTS (SELECT 1 FROM agente_maturidade p WHERE p.agente = c.{col})",
    "atlas_delegacoes": "DELETE FROM {tab} c WHERE NOT EXISTS (SELECT 1 FROM atlas_delegacoes p WHERE p.delegacao_id = c.{col})",
    "tartaro_erros": "UPDATE {tab} c SET {col} = NULL WHERE c.{col} IS NOT NULL "
                     "AND NOT EXISTS (SELECT 1 FROM tartaro_erros p WHERE p.erro_id = c.{col})",
    "tartaro_maturidade": "DELETE FROM {tab} c WHERE NOT EXISTS (SELECT 1 FROM tartaro_maturidade p WHERE p.escopo = c.{col})",
    "hercules_trabalhos": "UPDATE {tab} c SET {col} = NULL WHERE c.{col} IS NOT NULL "
                          "AND NOT EXISTS (SELECT 1 FROM hercules_trabalhos p WHERE p.trabalho_id = c.{col})",
    "omega_maturidade": "DELETE FROM {tab} c WHERE NOT EXISTS (SELECT 1 FROM omega_maturidade p WHERE p.escopo = c.{col})",
    "nemesis_auditoria_metricas": "DELETE FROM {tab} c WHERE NOT EXISTS (SELECT 1 FROM nemesis_auditoria_metricas p WHERE p.auditoria_id = c.{col})",
    "omega_agentes_registro": "UPDATE {tab} c SET {col} = NULL WHERE c.{col} IS NOT NULL "
                              "AND NOT EXISTS (SELECT 1 FROM omega_agentes_registro p WHERE p.entidade_id = c.{col})",
}


def _fk_nome(tab: str, col: str) -> str:
    return f"fk_{tab}_{col}"


def _fk_sql(tab: str, col: str, pai: str, pcol: str, on_delete) -> str:
    return (f"CONSTRAINT {_fk_nome(tab, col)} FOREIGN KEY ({col}) REFERENCES {pai}({pcol})"
            + (f" ON DELETE {on_delete}" if on_delete else ""))


def _com_fks(schema: str) -> str:
    """Põe as FOREIGN KEY de FKS dentro de cada CREATE TABLE (vale para banco novo, SQLite e PostgreSQL)."""
    for tab, col, pai, pcol, od in FKS:
        m = re.search(r"CREATE TABLE IF NOT EXISTS " + tab + r" \((.*?)\);", schema, re.S)
        assert m, tab
        corpo = m.group(1).rstrip()
        schema = schema[:m.start(1)] + corpo + ",\n    " + _fk_sql(tab, col, pai, pcol, od) + "\n" + schema[m.end(1):]
    return schema


def _pg_migrar_fks(cur) -> None:
    """PostgreSQL que já existia sem as ligações: completa os pais que faltam e cria cada FOREIGN KEY uma vez."""
    for tab, col, pai, pcol, od in FKS:
        cur.execute("SELECT 1 FROM pg_constraint WHERE conname = %s", (_fk_nome(tab, col),))
        if cur.fetchone():
            continue
        cur.execute(_PAI_NOVO[pai].format(tab=tab, col=col))
        cur.execute(f"ALTER TABLE {tab} ADD " + _fk_sql(tab, col, pai, pcol, od))
        cur.execute(f"CREATE INDEX IF NOT EXISTS idx_{tab}_{col}_fk ON {tab}({col})")


def garantir_modelo(nome) -> None:
    """Todo lugar que grava um modelo chama isto antes (o modelo é o pai na tabela `modelos`)."""
    if nome:
        execute("INSERT OR IGNORE INTO modelos(nome, visto_em) VALUES(?, ?)", (str(nome), time.time()))


def _pg_schema() -> list[str]:
    s = _com_fks(SCHEMA).replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
    s = re.sub(r"\bREAL\b", "DOUBLE PRECISION", s)
    s = re.sub(r"\bINTEGER\b", "BIGINT", s)
    return [x.strip() for x in s.split(";") if x.strip()]


_traducoes: dict[str, str] = {}
_INS = re.compile(r"^\s*INSERT\s+OR\s+(IGNORE|REPLACE)\s+INTO\s+(\w+)\s*\(([^)]*)\)", re.I | re.S)


def _pg(sql: str) -> str:
    """Traduz o SQL do Gateway para o PostgreSQL (com cache)."""
    t = _traducoes.get(sql)
    if t is not None:
        return t
    t = sql
    m = _INS.match(t)
    if m:
        modo, tabela, cols = m.group(1).upper(), m.group(2), [c.strip() for c in m.group(3).split(",")]
        t = "INSERT INTO" + t[m.start(2) - 1:]          # tira o "OR IGNORE/REPLACE"
        if modo == "IGNORE":
            t += " ON CONFLICT DO NOTHING"
        else:
            pk = PKS[tabela]
            resto = [c for c in cols if c not in pk]
            t += f" ON CONFLICT ({', '.join(pk)}) DO " + (
                "UPDATE SET " + ", ".join(f"{c}=EXCLUDED.{c}" for c in resto) if resto else "NOTHING")
    t = t.replace("%", "%%").replace("?", "%s")
    _traducoes[sql] = t
    return t


def usando_postgres() -> bool:
    return bool(_pg_url)


POOL_MAX = int(os.environ.get("GATEWAY_DB_POOL", "5"))
_pool = None
_pool_url = ""
_pool_sem = threading.BoundedSemaphore(POOL_MAX)
_pool_lock = threading.Lock()


class _Res:
    """O que `execute` devolve no PostgreSQL: só o rowcount (é o que o Gateway usa)."""

    def __init__(self, rowcount: int):
        self.rowcount = rowcount


def set_db_path(path: Path) -> None:
    """Usado nos testes: SQLite temporário. Com GATEWAY_TEST_PG_URL, usa esse PostgreSQL de teste (zerado)."""
    global _db_path, _pg_url
    _db_path = path
    _pg_url = os.environ.get("GATEWAY_TEST_PG_URL", "")
    _local.__dict__.clear()
    if _pg_url:
        execute("TRUNCATE " + ", ".join(list(PKS) + ["audit_events", "ai_usage"]) + " RESTART IDENTITY CASCADE")
        for semente in [x for x in _pg_schema() if "INSERT INTO apps" in x]:   # gateway e admin
            execute(semente)


def _pg_pool():
    """Pool com no máximo POOL_MAX conexões (padrão 5). Antes era uma conexão por thread, nunca fechada: em
    29/11/2026 os testes somaram dezenas e, com o OpenMetadata em dobro, o PostgreSQL bateu 100 de 100 e derrubou
    o Falador. Quem passa do teto espera a vez."""
    global _pool, _pool_url
    with _pool_lock:
        if _pool is not None and _pool_url == _pg_url:
            return _pool
        import psycopg2
        import psycopg2.extensions
        import psycopg2.extras
        import psycopg2.pool
        psycopg2.extensions.register_adapter(bool, lambda b: psycopg2.extensions.AsIs(int(b)))
        if _pool is not None:
            _pool.closeall()
        # 2 conexões ficam abertas (com mínimo 0 o pool fecha cada uma logo depois do uso)
        _pool = psycopg2.pool.ThreadedConnectionPool(min(2, POOL_MAX), POOL_MAX, _pg_url, connect_timeout=5,
                                                     application_name="gateway",
                                                     cursor_factory=psycopg2.extras.RealDictCursor)
        _pool_url = _pg_url
        c = _pool.getconn()
        try:
            c.autocommit = True
            with c.cursor() as cur:
                cur.execute("SELECT pg_advisory_lock(424242)")
                try:
                    for ddl in _pg_schema():
                        cur.execute(ddl)
                    cur.execute("ALTER TABLE atlas_delegacoes ADD COLUMN IF NOT EXISTS origem TEXT NOT NULL DEFAULT 'atlas'")
                    for col in ("solicitante", "explicacao"):
                        cur.execute(f"ALTER TABLE tartaro_erros ADD COLUMN IF NOT EXISTS {col} TEXT")
                    cur.execute("ALTER TABLE memoria_leituras ADD COLUMN IF NOT EXISTS temp_c REAL")
                    _pg_migrar_fks(cur)
                finally:
                    cur.execute("SELECT pg_advisory_unlock(424242)")
        finally:
            _pool.putconn(c)
        return _pool


def conn():
    """Só no SQLite (uma conexão por thread). No PostgreSQL só garante o pool e o esquema."""
    if _pg_url:
        return _pg_pool()
    c = getattr(_local, "conn", None)
    if c is not None and getattr(_local, "chave", None) == str(_db_path):
        return c
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(_db_path, timeout=30, isolation_level=None, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript(_com_fks(SCHEMA))
    if "temp_c" not in [r[1] for r in c.execute("PRAGMA table_info(memoria_leituras)")]:
        c.execute("ALTER TABLE memoria_leituras ADD COLUMN temp_c REAL")
    _local.conn = c
    _local.chave = str(_db_path)
    return c


def _pg_run(sql: str, params: tuple, buscar: str):
    import psycopg2
    pool = _pg_pool()
    # O pool mantém até `minconn` conexões ociosas: se todas caíram (ex.: PG reiniciou ou encerrou ociosa),
    # precisa descartar todas elas e ainda ter 1 tentativa para abrir conexão nova.
    tentativas = max(2, int(getattr(pool, "minconn", 2)) + 1)
    for tentativa in range(1, tentativas + 1):
        with _pool_sem:
            c = pool.getconn()
            quebrou = False
            try:
                c.autocommit = True
                with c.cursor() as cur:
                    cur.execute(_pg(sql), params)
                    if buscar == "todas":
                        return [dict(r) for r in cur.fetchall()] if cur.description else []
                    if buscar == "uma":
                        r = cur.fetchone() if cur.description else None
                        return dict(r) if r else None
                    return _Res(cur.rowcount)
            except (psycopg2.OperationalError, psycopg2.InterfaceError):
                quebrou = True               # conexão antiga caiu: descarta e tenta outra até abrir uma nova
                if tentativa == tentativas:
                    raise
            finally:
                pool.putconn(c, close=quebrou)


def execute(sql: str, params: Iterable[Any] = ()):
    if _pg_url:
        return _pg_run(sql, tuple(params), "nada")
    return conn().execute(sql, tuple(params))


def query(sql: str, params: Iterable[Any] = ()) -> list[dict]:
    if _pg_url:
        return _pg_run(sql, tuple(params), "todas")
    return [dict(r) for r in conn().execute(sql, tuple(params)).fetchall()]


def one(sql: str, params: Iterable[Any] = ()) -> dict | None:
    if _pg_url:
        return _pg_run(sql, tuple(params), "uma")
    r = conn().execute(sql, tuple(params)).fetchone()
    return dict(r) if r else None


def kv_get(key: str, default: Any = None) -> Any:
    r = one("SELECT v FROM kv WHERE k=?", (key,))
    return json.loads(r["v"]) if r else default


def kv_set(key: str, value: Any) -> None:
    execute("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
            (key, json.dumps(value, ensure_ascii=False)))


def now() -> float:
    return time.time()
