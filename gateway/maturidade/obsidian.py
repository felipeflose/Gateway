"""100 métricas exclusivas de 🕸️ Dédalo (`obsidian-graph` — prefixo OBS, dimensões O01..O10)."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from .. import talos_apps
from .base import Coletor, PgAppReader, fechar_resultado, porta_aberta

DIMENSOES_OBSIDIAN: tuple[dict[str, str], ...] = (
    {"id": "O01", "icone": "🗄️", "nome": "Persistência `obsidian_graph_db`"},
    {"id": "O02", "icone": "🕸️", "nome": "Motor de Grafo 2D/3D & Arestas"},
    {"id": "O03", "icone": "🧠", "nome": "Parsing, Classificação & Enriquecimento"},
    {"id": "O04", "icone": "🔍", "nome": "RAG, Embeddings & Memória Semântica"},
    {"id": "O05", "icone": "🎓", "nome": "Aulas MBA, Sync & Transcrição de Voz"},
    {"id": "O06", "icone": "🤖", "nome": "Bot Telegram, Relatórios & Digest"},
    {"id": "O07", "icone": "🏭", "nome": "Fábrica de Melhorias & Jira KAN-108"},
    {"id": "O08", "icone": "🐺", "nome": "Fila Única de IA & Auditoria Gateway"},
    {"id": "O09", "icone": "📚", "nome": "Higiene Git, DevSecOps & Catálogo"},
    {"id": "O10", "icone": "🚀", "nome": "Flask `:8091`, `/semideus` & Dédalo"},
)


def _tem(pasta: Path | None, *caminhos: str) -> bool:
    if not pasta:
        return False
    return any((pasta / c).exists() for c in caminhos)


def avaliar(ctx: dict[str, Any], *, persistir: bool = True) -> dict[str, Any]:
    """Calcula as 100 métricas 100% exclusivas do Obsidian Graph (`obsidian_graph_db` + `~/obsidian_graph_app`)."""
    pasta: Path | None = ctx["pasta"]
    repo = ctx["repo"]
    saude_s = ctx["saude_s"]
    slos_s = ctx["slos_s"]
    b_info = ctx["banco_info"] or {}
    bkp_app = ctx["bkp_app"]
    bkp_glob = ctx["bkp_global"]
    jobs_map = ctx["jobs_map"]
    now = float(ctx["now"])
    c = Coletor("OBS")

    with PgAppReader("obsidian_graph_db") as pg:
        n_docs = pg.count("documentos")
        bytes_docs = int(pg.scalar("SELECT COALESCE(SUM(bytes),0) FROM documentos", default=0) or 0) if pg.table_exists("documentos") else 0
        docs_validos = pg.count("documentos", "(dados IS NOT NULL) OR (COALESCE(texto,'') != '')")
        ult_doc = pg.scalar("SELECT MAX(atualizado_em) FROM documentos", default=0) if pg.table_exists("documentos") else 0
        ult_doc_ts = ult_doc.timestamp() if hasattr(ult_doc, "timestamp") else float(ult_doc or 0)
        n_grafo_doc = pg.count("documentos", "LOWER(nome) LIKE '%graph%' OR LOWER(nome) LIKE '%grafo%' OR LOWER(nome) LIKE '%node%'")
        n_emb_doc = pg.count("documentos", "LOWER(nome) LIKE '%embed%' OR LOWER(nome) LIKE '%rag%' OR LOWER(nome) LIKE '%index%' OR LOWER(nome) LIKE '%vector%'")
        n_fila_tar = pg.count("fila_tarefas")
        grafo_nos_ok = False
        if pg.table_exists("documentos"):
            row_g = pg.one("SELECT dados FROM documentos WHERE (LOWER(nome) LIKE '%graph%' OR LOWER(nome) LIKE '%grafo%') AND dados IS NOT NULL ORDER BY bytes DESC LIMIT 1")
            dg = row_g.get("dados")
            if isinstance(dg, str):
                try:
                    dg = json.loads(dg)
                except Exception:
                    dg = None
            if isinstance(dg, dict) and (dg.get("nodes") or dg.get("links") or dg.get("edges")):
                grafo_nos_ok = True

    # ---------------- O01: Persistência `obsidian_graph_db` (10) ----------------
    c.add("O01", "obs_o01_docs_tot", "Documentos persistidos em `obsidian_graph_db`", n_docs, ">= 5", n_docs >= 5,
          "Total de objetos de estado gravados na tabela `documentos`.", "Substitui JSONs soltos por estado transacional em PostgreSQL.", "Migrar todo estado restante para `documentos` via `pgjson.py`.", 2, warn=(n_docs >= 1))
    kb_docs = round(bytes_docs / 1024.0, 1)
    c.add("O01", "obs_o01_docs_volume", "Volume estruturado em `documentos`", f"{kb_docs} KB", "> 0 KB", bytes_docs > 0,
          "Soma dos bytes armazenados em `obsidian_graph_db.documentos`.", "Comprova conteúdo real persistido além de chaves vazias.", "Sincronizar notas e grafo para popular `documentos`.", 2)
    docs_val_pct = round(docs_validos / max(1, n_docs) * 100, 1) if n_docs else 0.0
    c.add("O01", "obs_o01_docs_validos", "Documentos com payload (`dados`/`texto`) válido", f"{docs_val_pct}% ({docs_validos}/{n_docs})", "100%", n_docs > 0 and docs_validos == n_docs,
          "Porcentagem de linhas com conteúdo JSON ou texto preenchido.", "Evita documentos vazios quebrando geração do grafo.", "Validar conteúdo antes de dar upsert em `documentos`.", 3)
    idade_doc_d = round((now - ult_doc_ts) / 86400.0, 1) if ult_doc_ts else 999.0
    c.add("O01", "obs_o01_frescor_docs", "Frescor da última escrita em `documentos`", f"{idade_doc_d}d" if ult_doc_ts else "-", "<= 30d", ult_doc_ts > 0 and idade_doc_d <= 30.0,
          "Tempo desde a atualização mais recente em `obsidian_graph_db`.", "Mostra que o grafo/notas continua recebendo atualizações.", "Rodar ciclo de sincronização com o vault do Obsidian.", 3, warn=(ult_doc_ts > 0 and idade_doc_d <= 90.0))
    c.add("O01", "obs_o01_pgjson", "Camada `pgjson.py` presente no código", "sim" if _tem(pasta, "pgjson.py") else "não", "sim", _tem(pasta, "pgjson.py"),
          "Abstração que lê e grava documentos no PostgreSQL no lugar de arquivos locais.", "Mantém compatibilidade com os agentes sem perder atomicidade do PG.", "Centralizar todas as leituras de estado em `pgjson.py`.", 2)
    c.add("O01", "obs_o01_fila_tarefas", "Fila de tarefas Telegram (`fila_tarefas`) enxuta", n_fila_tar, "<= 50", n_fila_tar <= 50,
          "Pendências acumuladas na tabela `fila_tarefas`.", "Acúmulo alto indica tarefas do bot travadas sem processamento.", "Processar ou expurgar tarefas antigas em `fila_tarefas`.", 3)
    b_score = float(b_info.get("score_pct") or 0.0)
    b_sem_pk = len(b_info.get("sem_chave_primaria") or [])
    b_orfaos = int(b_info.get("orfaos_total") or 0)
    c.add("O01", "obs_o01_demeter_score", "Saúde do `obsidian_graph_db` na Deméter", f"{b_score}%", ">= 90%", bool(b_info) and b_score >= 90.0,
          "Nota consolidada do banco do Obsidian Graph na auditoria Deméter.", "Atesta banco rápido, limpo e protegido por backup.", "Corrigir eventuais pendências listadas na aba 🗄️ Bancos.", 3)
    c.add("O01", "obs_o01_pk_orfaos", "Zero sem PK e zero órfãos no banco", f"PK:{b_sem_pk} Orf:{b_orfaos}", "0 / 0", bool(b_info) and b_sem_pk == 0 and b_orfaos == 0,
          "Integridade de chaves primárias e relacionamentos.", "Garante backups e migrações sem inconsistência.", "Manter PKs em todas as tabelas do `obsidian_graph_db`.", 2)
    bkp_rec = bkp_glob.get("idade_h") is not None and float(bkp_glob.get("idade_h")) <= 36.0
    c.add("O01", "obs_o01_backup_drive", "Backup diário conferido no Google Drive", "OK" if (bkp_app.get("conferido") and bkp_rec) else "pendente", "OK <= 36h", bool(bkp_app.get("conferido")) and bkp_rec,
          "Dump diário de `obsidian_graph_db` validado com `pg_restore --list`.", "Protege todo o grafo, backlog e documentos salvos.", "Verificar rotina de backup na aba 🗄️ Bancos.", 2)
    b_diag = bool(b_info.get("tem_diagrama_svg") or b_info.get("tem_diagrama_png"))
    c.add("O01", "obs_o01_diagrama_er", "Diagrama ER do `obsidian_graph_db` gerado", "sim" if b_diag else "não", "sim", b_diag,
          "Diagrama visual SVG/PNG das tabelas do banco.", "Ajuda humanos e agentes a entenderem o esquema em segundos.", "Regenerar diagramas via Deméter/DBA.", 3)

    # ---------------- O02: Motor de Grafo 2D/3D & Arestas (10) ----------------
    c.add("O02", "obs_o02_graph_gen", "Gerador principal de grafo (`agent_graph_generator.py`)", "sim" if _tem(pasta, "agent_graph_generator.py") else "não", "sim", _tem(pasta, "agent_graph_generator.py"),
          "Constrói a estrutura de nós e conexões do grafo de conhecimento.", "Coração da visualização 2D/3D do Obsidian Graph.", "Manter geração desacoplada e testável.", 1)
    c.add("O02", "obs_o02_pregraph", "Pré-processador de grafo (`agent_pregraph.py`)", "sim" if _tem(pasta, "agent_pregraph.py") else "não", "sim", _tem(pasta, "agent_pregraph.py"),
          "Normaliza metadados e tags das notas antes de montar o grafo.", "Evita nós duplicados ou desconexos no grafo final.", "Executar pré-grafo antes da geração completa.", 2)
    c.add("O02", "obs_o02_edge", "Motor de criação de arestas (`agent_edge.py`)", "sim" if _tem(pasta, "agent_edge.py") else "não", "sim", _tem(pasta, "agent_edge.py"),
          "Calcula relações semânticas e links cruzados entre notas.", "Qualidade das arestas define o valor real do grafo.", "Calibrar pesos e limiares de conexão em `agent_edge.py`.", 2)
    c.add("O02", "obs_o02_visual", "Camada visual 2D/3D (`agent_visual.py`)", "sim" if _tem(pasta, "agent_visual.py") else "não", "sim", _tem(pasta, "agent_visual.py"),
          "Prepara cores, clusters e estilos visuais dos nós.", "Facilita leitura rápida de domínios e tópicos.", "Manter paleta consistente por categoria de nota.", 3)
    c.add("O02", "obs_o02_doc_grafo", "Grafo salvo em `obsidian_graph_db`", f"{n_grafo_doc} doc(s)", ">= 1", n_grafo_doc >= 1,
          "Presença de documento de grafo materializado no PostgreSQL.", "Permite servir o grafo instantaneamente na porta `:8091`.", "Gerar e salvar grafo atualizado em `documentos`.", 2)
    c.add("O02", "obs_o02_nos_arestas", "Estrutura nodes/links válida no grafo", "sim" if grafo_nos_ok else "verificar", "sim", grafo_nos_ok,
          "Verifica se o JSON salvo contém listas reais de nós e arestas.", "Impede tela em branco ao abrir a interface D3.", "Validar estrutura `nodes`/`links` antes de persistir.", 3)
    c.add("O02", "obs_o02_pipeline_cat", "Pipeline `grafo_conhecimento` catalogado", "sim" if (ctx["cat_cfg"].get("pipelines")) else "não", "sim", bool(ctx["cat_cfg"].get("pipelines")),
          "Pipeline declarado no manifesto para governança OpenMetadata.", "Registra linhagem de notas Obsidian → grafo.", "Manter `catalog.pipelines` no `gateway.app.json`.", 2)
    tem_d3 = _tem(pasta, "templates", "static")
    c.add("O02", "obs_o02_web_d3", "Templates/assets D3 da interface presentes", "sim" if tem_d3 else "não", "sim", tem_d3,
          "Pasta `templates/` ou `static/` com canvas D3/HTML.", "Entrega a visualização interativa ao operador.", "Manter assets web organizados em `static/` e `templates/`.", 2)
    c.add("O02", "obs_o02_modularidade", "Arquivos modulares enxutos (<= 450 lin./méd.)", f"{round(repo['linhas_total'] / max(1, repo['py_files']), 1)} lin.", "<= 450", repo["py_files"] > 0 and (repo["linhas_total"] / repo["py_files"]) <= 450.0,
          "Tamanho médio dos módulos Python do projeto.", "Facilita edições cirúrgicas pela Esteira SDLC com LLMs 7B–14B.", "Dividir agentes acima de 600 linhas em helpers menores.", 4)
    c.add("O02", "obs_o02_sem_monolito", "Sem arquivo monolito (> 2000 linhas)", f"{repo['maior_arquivo_linhas']} ({repo['maior_arquivo_nome'] or '-'})", "<= 2000", repo["maior_arquivo_linhas"] <= 2000,
          "Nenhum módulo ultrapassa 2000 linhas.", "Evita estouro de janela de contexto das LLMs.", "Manter cada agente focado em uma responsabilidade.", 3)

    # ---------------- O03: Parsing, Classificação & Enriquecimento (10) ----------------
    for nome_m, arq, oqe in (
        ("Parser de notas Markdown", "agent_parser.py", "Extrai frontmatter, links `[[...]]` e blocos das notas."),
        ("Classificador temático", "agent_classifier.py", "Rotula cada nota e aula por área e assunto."),
        ("Enriquecedor semântico", "agent_enricher.py", "Adiciona resumos, entidades e contexto às notas."),
        ("Sanitizador de notas", "agent_sanitizer.py", "Corrige formatação, links quebrados e duplicatas."),
        ("Curador de qualidade (`agent_perfect.py`)", "agent_perfect.py", "Verifica padrões estruturais das notas do Vault."),
        ("Núcleo cognitivo (`agent_core.py`)", "agent_core.py", "Concentra clientes, prompts e regras centrais dos agentes."),
        ("Caixa de ferramentas (`agent_tools.py`)", "agent_tools.py", "Ferramentas auxiliares usadas pelos agentes do grafo."),
        ("Orquestrador dos agentes", "agent_orchestrator.py", "Coordena ordem de execução parsing → grafo → RAG."),
        ("Auditor interno de consistência", "agent_auditor.py", "Audita cobertura de notas e lacunas no grafo."),
        ("Monitor de saúde (`agent_health.py`)", "agent_health.py", "Verifica integridade interna dos serviços do Obsidian."),
    ):
        mid = "obs_o03_" + arq.replace(".py", "")
        c.add("O03", mid, nome_m, "sim" if _tem(pasta, arq) else "não", "sim", _tem(pasta, arq),
              oqe, "Etapa essencial do pipeline modular do Obsidian Neural Graph.", f"Manter `{arq}` coeso e coberto por testes.", 2)

    # ---------------- O04: RAG, Embeddings & Memória Semântica (10) ----------------
    mods_decl = [str(m) for m in ctx["modelos_decl"]]
    tem_emb = any("embed" in m.lower() for m in mods_decl)
    tem_g4 = any("gemma" in m.lower() or "qwen" in m.lower() or "phi" in m.lower() for m in mods_decl)
    c.add("O04", "obs_o04_mod_rag", "Motor RAG ativo (`agent_rag.py`)", "sim" if _tem(pasta, "agent_rag.py") else "não", "sim", _tem(pasta, "agent_rag.py"),
          "Busca semântica sobre notas do Obsidian e aulas MBA.", "Permite responder perguntas citando notas exatas do Vault.", "Manter índice vetorial sincronizado com as notas novas.", 2)
    c.add("O04", "obs_o04_model_embed", "Modelo de embeddings declarado (`nomic-embed-text`)", "sim" if tem_emb else "ausente", "declarado", tem_emb,
          "Declara modelo de vetorização no manifesto do Gateway.", "Evita rodar embeddings pesados ou fora da fila controlada.", "Manter `nomic-embed-text:latest` em `ai.models`.", 2)
    c.add("O04", "obs_o04_model_llm", "Modelos LLM de raciocínio declarados", f"{len(mods_decl)} modelo(s)", "declarados", tem_g4 and len(mods_decl) >= 2,
          "Modelos configurados em `gateway.app.json` para síntese/classificação.", "Alinha expectativa do app com o Arsenal do Prometeu.", "Declarar modelos compatíveis com 16 GB RAM.", 2)
    c.add("O04", "obs_o04_emb_pg", "Índice/vetores RAG salvos em `documentos`", n_emb_doc, ">= 1", n_emb_doc >= 1,
          "Presença de documentos de índice/embeddings em `obsidian_graph_db`.", "Garante persistência sem depender de arquivos locais voláteis.", "Persistir índice/cache RAG em `obsidian_graph_db`.", 4)
    c.add("O04", "obs_o04_ctx_seguro", "Contexto `num_ctx` seguro nas chamadas RAG", "ok" if not repo["num_ctx_alto"] else "alto", "ok", not repo["num_ctx_alto"],
          "Evita prompts RAG com `num_ctx >= 16384` travando o Mac Mini.", "Mantém RAG responsivo sem causar swap crítico.", "Limitar chunks recuperados e manter `num_ctx <= 8192`.", 3)
    c.add("O04", "obs_o04_sem_heavy", "Sem modelos proibidos (>10 GB) declarados", "ok" if not ctx["tem_heavy"] else "heavy", "ok", not ctx["tem_heavy"],
          "Confirma respeito ao teto de memória dos 16 GB.", "Modelos grandes congelam o Gateway durante consultas.", "Substituir qualquer modelo >14B por modelos até 9B/14B Q4.", 2)
    c.add("O04", "obs_o04_atualiza_ai", "Módulo `AtualizaAI/` presente e organizado", "sim" if _tem(pasta, "AtualizaAI") else "não", "sim", _tem(pasta, "AtualizaAI"),
          "Subsistema de atualização e curadoria de conhecimento de IA.", "Mantém base de conhecimento atualizada automaticamente.", "Revisar scripts de `AtualizaAI/` para usar Fila Gateway.", 3)
    c.add("O04", "obs_o04_usa_env", "Configuração segura via variáveis de ambiente", "sim" if repo["usa_getenv"] else "não", "sim", repo["usa_getenv"],
          "Lê caminhos do Vault, chaves e URL do Gateway via `os.getenv`.", "Permite rodar localmente e em testes sem alterar código.", "Evitar caminhos absolutos ou tokens fixos em código.", 2)
    c.add("O04", "obs_o04_client_ref", "Idempotência e correlação (`client_ref` / `task_id`)", "sim" if repo["usa_client_ref"] else "não", "sim", repo["usa_client_ref"],
          "Rastreia tarefas submetidas ao Gateway por referência única.", "Evita chamadas duplicadas no reprocessamento de notas.", "Incluir `client_ref` nas requisições ao Gateway.", 4)
    c.add("O04", "obs_o04_ai_sucesso_7d", "Taxa de sucesso de IA na Fila Gateway (7d)", f"{ctx['taxa_ai_7']}%", ">= 85%", ctx["taxa_ai_7"] >= 85.0,
          "Porcentagem de chamadas IA de `obsidian-graph` concluídas sem erro em 7d.", "Mede estabilidade real do RAG e classificação via Gateway.", "Ajustar timeouts e modelo junto ao Prometeu se cair.", 4, warn=(ctx["taxa_ai_7"] >= 70.0))

    # ---------------- O05: Aulas MBA, Sync & Transcrição de Voz (10) ----------------
    c.add("O05", "obs_o05_agent_mba", "Processador de aulas MBA (`agent_mba.py`)", "sim" if _tem(pasta, "agent_mba.py") else "não", "sim", _tem(pasta, "agent_mba.py"),
          "Estrutura e resume conteúdos das aulas do MBA para o Obsidian.", "Transforma aulas densas em notas ligadas ao grafo.", "Manter parser e templates das aulas em `agent_mba.py`.", 2)
    c.add("O05", "obs_o05_sync_mba", "Sincronizador MBA ↔ Vault (`agent_sync_mba.py`)", "sim" if _tem(pasta, "agent_sync_mba.py") else "não", "sim", _tem(pasta, "agent_sync_mba.py"),
          "Mantém novas aulas sincronizadas sem sobrescrever notas manuais.", "Evita perda de anotações pessoais no Vault.", "Executar sync incremental idempotente.", 2)
    c.add("O05", "obs_o05_agent_voice", "Módulo de voz/áudio (`agent_voice.py`)", "sim" if _tem(pasta, "agent_voice.py") else "não", "sim", _tem(pasta, "agent_voice.py"),
          "Transcreve ou gera áudio a partir de comandos e aulas.", "Agiliza captura de ideias por voz direto para o Vault.", "Rotear Whisper pelo Gateway quando disponível.", 3)
    c.add("O05", "obs_o05_sem_bin_gigante", "Zero binários > 50 MB perdidos no código", repo["arquivo_gigante_git"], "= 0", repo["arquivo_gigante_git"] == 0,
          "Garante que vídeos/áudios de aulas não ficam soltos no Git.", "Preserva clonagem rápida dos worktrees da Esteira SDLC.", "Mover mídias de aulas para Drive/`data/`.", 2)
    c.add("O05", "obs_o05_pasta_enxuta", "Código enxuto sem peso morto (<= 500 MB)", f"{repo['pasta_mb']} MB", "<= 500 MB", repo["pasta_mb"] <= 500.0,
          "Tamanho do repositório sem `.venv`, `.git` e `data/`.", "Mantém SSD interno saudável.", "Limpar artefatos temporários e caches antigos.", 3)
    c.add("O05", "obs_o05_zero_lixo", "Zero arquivos temporários `.tmp`/`.bak`", repo["lixo_tmp"], "= 0", repo["lixo_tmp"] == 0,
          "Sobras de edição ou sync interrompido fora do `.gitignore`.", "Mantém a árvore limpa para entregas da Esteira.", "Remover sobras `.tmp`/`.bak` antigas.", 3)
    c.add("O05", "obs_o05_changelog", "`CHANGELOG.md` documentado", "sim" if _tem(pasta, "CHANGELOG.md") else "não", "sim", _tem(pasta, "CHANGELOG.md"),
          "Histórico legível das evoluções do projeto.", "Facilita entender quando cada recurso de MBA/grafo entrou.", "Registrar marcos importantes no `CHANGELOG.md`.", 3)
    c.add("O05", "obs_o05_readme", "`README.md` atualizado", "sim" if repo["tem_readme"] else "não", "sim", repo["tem_readme"],
          "Guia rápido de arquitetura, variáveis e execução local.", "Reduz atrito para novos agentes e sessões.", "Manter comandos e rotas corretas no `README.md`.", 2)
    c.add("O05", "obs_o05_dockerfile", "`Dockerfile` e deps (`requirements.txt`)", "sim" if (_tem(pasta, "Dockerfile") and repo["tem_deps"]) else "não", "sim", _tem(pasta, "Dockerfile") and repo["tem_deps"],
          "Definição reprodutível de ambiente e dependências.", "Facilita portabilidade e auditoria de pacotes.", "Manter `requirements.txt` sincronizado com o `.venv`.", 3)
    c.add("O05", "obs_o05_env_example", "Modelo `.env.example` documentado", "sim" if _tem(pasta, ".env.example") else "não", "sim", _tem(pasta, ".env.example"),
          "Lista todas as variáveis necessárias sem expor valores reais.", "Evita esquecer variáveis ao subir ou migrar ambiente.", "Atualizar `.env.example` quando adicionar nova config.", 2)

    # ---------------- O06: Bot Telegram, Relatórios & Digest (10) ----------------
    c.add("O06", "obs_o06_agent_bot", "Bot Telegram (`agent_bot.py`)", "sim" if _tem(pasta, "agent_bot.py") else "não", "sim", _tem(pasta, "agent_bot.py"),
          "Interface conversacional no Telegram para consultar o grafo/notas.", "Permite busca rápida pelo celular.", "Manter handlers resilientes a timeouts.", 2)
    c.add("O06", "obs_o06_report", "Gerador de relatórios (`agent_report.py` + client)", "sim" if (_tem(pasta, "agent_report.py") and _tem(pasta, "agent_report_client.py")) else "não", "sim", _tem(pasta, "agent_report.py") and _tem(pasta, "agent_report_client.py"),
          "Compila status, descobertas e métricas do grafo em relatórios.", "Entrega sínteses periódicas acionáveis.", "Garantir geração sem travar o loop do Flask.", 3)
    c.add("O06", "obs_o06_digest", "Digest diário automático (`daily_digest.py`)", "sim" if _tem(pasta, "daily_digest.py") else "não", "sim", _tem(pasta, "daily_digest.py"),
          "Resumo diário de notas conectadas e pendências.", "Mantém o operador informado sem precisar abrir o painel.", "Verificar agendamento e entrega limpa do digest.", 3)
    c.add("O06", "obs_o06_mystery", "Simulador/teste de usuário (`mystery_client.py`)", "sim" if _tem(pasta, "mystery_client.py") else "não", "sim", _tem(pasta, "mystery_client.py"),
          "Cliente de prova contínua testando respostas reais do sistema.", "Detecta degradação de UX antes do usuário final.", "Executar cenários do `mystery_client` em testes.", 3)
    c.add("O06", "obs_o06_annoying", "Crítico contínuo (`annoying_user.py`)", "sim" if _tem(pasta, "annoying_user.py") else "não", "sim", _tem(pasta, "annoying_user.py"),
          "Estressa o sistema com perguntas difíceis para achar lacunas.", "Força melhoria contínua da cobertura semântica.", "Rodar periodicamente como benchmark de qualidade.", 4)
    c.add("O06", "obs_o06_approval", "Checagem de aprovações (`check_pending_approval.py`)", "sim" if _tem(pasta, "check_pending_approval.py") else "não", "sim", _tem(pasta, "check_pending_approval.py"),
          "Verifica tarefas ou mudanças aguardando aval humano.", "Impede pendências esquecidas indefinidamente.", "Integrar avisos pendentes ao resumo diário.", 3)
    c.add("O06", "obs_o06_zero_json_solto", "Zero JSONs de estado soltos na raiz (`pgjson`)", f"{repo['json_soltos_raiz']} JSON(s)", "= 0", repo["json_soltos_raiz"] == 0,
          "Detecta legados como `agent_bot_state.json` ou `agent_history.json` fora do PG.", "Garante a lei única de estado no PostgreSQL sem divergência.", "Migrar JSONs legados para `obsidian_graph_db.documentos` e remover da raiz.", 4, warn=(repo["json_soltos_raiz"] <= 2))
    c.add("O06", "obs_o06_wa_config", "Canal WhatsApp configurado no manifesto", "sim" if (ctx["wa_cfg"].get("group") or ctx["wa_cfg"].get("send_to")) else "pendente", "sim", bool(ctx["wa_cfg"].get("group") or ctx["wa_cfg"].get("send_to")),
          "Liga notificações do Obsidian Graph ao hub WhatsApp do Gateway.", "Unifica avisos junto com os demais Semideuses.", "Adicionar bloco `whatsapp` ao `gateway.app.json`.", 3)
    c.add("O06", "obs_o06_wa_dead", "Zero mensagens WhatsApp mortas (`wa_outbox`)", ctx["wa_dead"], "= 0", ctx["wa_dead"] == 0,
          "Sem falhas definitivas de envio pelo Gateway.", "Garante entrega confiável de alertas.", "Reprocessar outbox no Hermes se houver dead.", 3)
    c.add("O06", "obs_o06_wh_fail", "Zero webhooks falhos (`webhook_queue`)", ctx["wh_fail"], "= 0", ctx["wh_fail"] == 0,
          "Webhooks do Gateway para o app entregues sem erro.", "Mantém integração síncrona limpa.", "Verificar endpoint de callback caso haja falha.", 3)

    # ---------------- O07: Fábrica de Melhorias & Jira KAN-108 (10) ----------------
    fab_ok = _tem(pasta, "run_factory_cycle.py") and _tem(pasta, "run_daily_improvements.py")
    c.add("O07", "obs_o07_factory", "Ciclo de fábrica + melhorias diárias", "sim" if fab_ok else "não", "sim", fab_ok,
          "Presença de `run_factory_cycle.py` e `run_daily_improvements.py`.", "Automatiza identificação e aplicação de melhorias.", "Garantir que o ciclo diário use o Gateway/Esteira.", 3)
    plan_ok = _tem(pasta, "run_weekly_planning.py") and _tem(pasta, "run_weekly_review.py")
    c.add("O07", "obs_o07_weekly", "Planejamento & revisão semanal automatizados", "sim" if plan_ok else "não", "sim", plan_ok,
          "Scripts `run_weekly_planning.py` e `run_weekly_review.py`.", "Fecha o ciclo semanal de backlog e prioridades.", "Consolidar histórico semanal em `documentos`.", 3)
    bl_ok = _tem(pasta, "generate_dynamic_backlog.py") and _tem(pasta, "generate_rich_backlog.py") and _tem(pasta, "qualify_backlog.py")
    c.add("O07", "obs_o07_backlog_gen", "Qualificador e geradores de backlog", "sim" if bl_ok else "não", "sim", bl_ok,
          "Gera e qualifica demandas estruturadas antes de virarem cards.", "Melhora precisão das specs enviadas ao Jira.", "Alinhar critérios de qualificação com o 🧭 Odisseu.", 3)
    n_impl = len(list((pasta / "implemented_improvements").glob("*.py"))) if (pasta and (pasta / "implemented_improvements").is_dir()) else 0
    c.add("O07", "obs_o07_impl_hist", "Histórico de melhorias implementadas", f"{n_impl} módulo(s)", ">= 5", n_impl >= 5,
          "Arquivos `KAN-*_impl.py` registrados em `implemented_improvements/`.", "Demonstra alto volume histórico de entregas automatizadas.", "Garantir testes cobrindo as melhorias ativas.", 3)
    c.add("O07", "obs_o07_jira_cli", "Cliente Jira + Épico `KAN-108` ativo", ctx["manifest"].get("jira_epic") or "-", "KAN-108", _tem(pasta, "jira_client.py") and ctx["manifest"].get("jira_epic") == "KAN-108",
          "Conexão direta com o épico oficial `KAN-108` no Jira.", "Centraliza milagres de Dédalo na Esteira SDLC.", "Manter `jira_epic: KAN-108` no `gateway.app.json`.", 2)
    c.add("O07", "obs_o07_sdlc_pronto", "Bloco `sdlc` + comando `testes` configurados", "sim" if (ctx["sdlc_cfg"].get("pasta") and ctx["sdlc_cfg"].get("testes")) else "não", "sim", bool(ctx["sdlc_cfg"].get("pasta") and ctx["sdlc_cfg"].get("testes")),
          "Habilita a Esteira SDLC autônoma em `~/obsidian_graph_app`.", "Sem `sdlc.testes` a esteira não consegue validar patches.", "Manter comando pytest funcionando rapidamente.", 2)
    c.add("O07", "obs_o07_odisseu_audit", "Cards `KAN-108` auditados no Odisseu", ctx["od_tot"], ">= 1", ctx["od_tot"] >= 1 or ctx["mil_tot"] >= 1,
          "Garante que as demandas do app passaram pelo portão SDD.", "Evita retrabalho na execução por LLM local.", "Auditar cards de `KAN-108` no Odisseu.", 3)
    c.add("O07", "obs_o07_odisseu_nota", "Nota média SDD no Odisseu (`>= 85`)", f"{ctx['od_nota_med']}/100 ({ctx['od_pct']}% ok)", ">= 85", ctx["od_nota_med"] >= 85.0 and ctx["od_del"] == 0,
          "Qualidade média dos cards de `obsidian-graph`.", "Assegura alta taxa de aprovação de primeira na Esteira.", "Corrigir cards delegados ou abaixo de 85.", 4, warn=(ctx["od_nota_med"] >= 70.0))
    c.add("O07", "obs_o07_milagres", "Milagres de Dédalo bem especificados", f"{ctx['mil_od_pct']}% ({ctx['mil_od_ok']}/{ctx['mil_tot']})" if ctx["mil_tot"] else "sem milagres", ">= 80%", ctx["mil_od_pct"] >= 80.0,
          "Qualidade SDD dos cards criados pelo chat de Dédalo.", "Prova autonomia de especificação do Semideus.", "Refinar exemplos de prece de Dédalo se cair.", 3)
    c.add("O07", "obs_o07_atlas_limpo", "Zero ocorrências abertas no Atlas + entrega OK", f"{ctx['atlas_ab']} abertas · {ctx['esteira_ok_pct']}%", "0 abertas", ctx["atlas_ab"] == 0 and ctx["esteira_ok_pct"] >= 60.0,
          "Ausência de travamentos recorrentes na Esteira SDLC.", "Indica saúde plena da esteira para o repositório.", "Resolver qualquer erro reportado na aba 🏛️ Atlas.", 4)

    # ---------------- O08: Fila Única de IA & Auditoria Gateway (10) ----------------
    c.add("O08", "obs_o08_sem_ollama_dir", "Zero chamadas diretas ao Ollama (:11434)", "limpo" if not repo["chama_ollama_direto"] else "chama direto!", "limpo", not repo["chama_ollama_direto"],
          "Verifica se o código evita bypass direto na porta `11434` do Ollama.", "Bypass quebra o controle de 16 GB RAM e causa OOM/swap.", "Migrar chamadas diretas restantes para `gateway_client` (`/v1/ai/complete`).", 2)
    c.add("O08", "obs_o08_usa_gw_cli", "Integração oficial com Fila Única Gateway", "sim" if repo["usa_gateway_client"] else "não", "sim", repo["usa_gateway_client"],
          "Uso explícito do cliente HTTP da fila do Gateway.", "Centraliza métricas, prioridades e proteção térmica/RAM.", "Importar `gateway_client` em `agent_core.py`.", 2)
    c.add("O08", "obs_o08_ai_24h", "Sucesso na Fila Única de IA (24h)", f"{ctx['taxa_ai_24']}%", ">= 85%", ctx["taxa_ai_24"] >= 85.0,
          "Concluídas sem erro em `ai_tasks` nas últimas 24h.", "Garante resposta estável para RAG e bot.", "Analisar eventuais falhas na aba Fila de IA.", 4)
    c.add("O08", "obs_o08_ai_to", "Taxa de timeout IA (24h <= 5%)", f"{ctx['taxa_to_24']}%", "<= 5%", ctx["taxa_to_24"] <= 5.0,
          "Prompts que excederam tempo limite.", "Evita congestionamento na fila única.", "Reduzir prompts extensos ou trocar modelo.", 4)
    c.add("O08", "obs_o08_ai_presas", "Zero tarefas IA presas (>20 min)", ctx["presas_ai"], "= 0", ctx["presas_ai"] == 0,
          "Tarefas presas de `obsidian-graph` na fila.", "Mantém o worker fluido.", "Acionar Cérbero em caso de travamento.", 3)
    c.add("O08", "obs_o08_ai_dur", "Duração & espera médias saudáveis na Fila IA", f"dur {ctx['dur_ai_7']}s · esp {ctx['esp_ai_7']}s", "<=120s / <=60s", ctx["dur_ai_7"] <= 120.0 and ctx["esp_ai_7"] <= 60.0,
          "Velocidade de atendimento na Fila Única (7d).", "Mantém interações no bot e painel responsivas.", "Usar modelos `4B–7B` para tarefas rápidas.", 4)
    c.add("O08", "obs_o08_aud_ativa", "Presença ativa na auditoria da Nêmesis", ctx["aud7_tot"], ">= 1", ctx["aud7_tot"] >= 1 or ctx["ai7_tot"] >= 1,
          "Eventos registrados no Gateway nos últimos 7 dias.", "Garante rastreabilidade centralizada.", "Emitir eventos/chamadas passando pelo Gateway.", 3)
    c.add("O08", "obs_o08_aud_erro", "Taxa de erro e latência na auditoria (24h)", f"{ctx['taxa_aud_24']}% · {ctx['lat_aud_24']}ms", "<=5% · <=2s", ctx["taxa_aud_24"] <= 5.0 and ctx["lat_aud_24"] <= 2000.0,
          "Estabilidade e rapidez das chamadas auditadas.", "Detecta degradação silenciosa na comunicação.", "Corrigir erros de integração se taxa subir.", 4)
    c.add("O08", "obs_o08_aud_denied", "Zero acessos negados e zero loops de erro (24h)", f"den:{ctx['aud24_den']} loop:{ctx['top_err_rec']}", "0 / <5", ctx["aud24_den"] == 0 and ctx["top_err_rec"] < 5,
          "Autenticação válida e ausência de loops repetidos.", "Protege contra retry infinito consumindo CPU/logs.", "Validar `GATEWAY_TOKEN` e backoff.", 4)
    c.add("O08", "obs_o08_logging", "Logging estruturado ativo + logs enxutos", f"{repo['logs_mb']} MB", "logging <= 250 MB", repo["usa_logging"] and repo["logs_mb"] <= 250.0,
          "Uso do módulo `logging` sem inflar disco com logs.", "Facilita troubleshooting pós-erro.", "Usar `RotatingFileHandler` se pasta `logs/` crescer.", 3)

    # ---------------- O09: Higiene Git, DevSecOps & Catálogo (10) ----------------
    c.add("O09", "obs_o09_git_ativo", "Repositório Git válido e sem conflitos", f"{repo['git_commits_total']} commits", "válido", repo["git_ok"] and repo["git_conflitos"] == 0 and repo["git_commits_total"] >= 5,
          "Versionamento sólido com histórico completo para rollback.", "Base para qualquer operação segura na Esteira.", "Resolver conflitos e commitar incrementos.", 1)
    c.add("O09", "obs_o09_git_30d", "Atividade de commits recente (30d)", repo["git_commits_30d"], ">= 1", repo["git_commits_30d"] >= 1,
          "Indica manutenção ativa recente no código.", "Repositórios parados acumulam dívidas de compatibilidade.", "Manter entregas regulares pelo Gateway/SDLC.", 3)
    c.add("O09", "obs_o09_arvore_limpa", "Árvore Git organizada (<= 10 sujos)", f"{repo['git_sujos']} arquivo(s)", "<= 10", repo["git_sujos"] <= 10,
          "Evita acúmulo de alterações locais fora de commit.", "Minimiza conflitos ao criar worktree SDLC.", "Revisar e commitar mudanças locais pendentes.", 4, warn=(repo["git_sujos"] <= 25))
    c.add("O09", "obs_o09_gitignore", "`.gitignore` protegendo `.env` + fora do Git", "sim" if (repo["tem_gitignore"] and repo["gitignore_env"] and not repo["env_rastreado_git"]) else "alerta", "sim", repo["tem_gitignore"] and repo["gitignore_env"] and not repo["env_rastreado_git"],
          "Garante que segredos de API Telegram/Groq/PG nunca vão ao histórico Git.", "Regra essencial de segurança.", "Adicionar `.env` no `.gitignore`.", 2)
    c.add("O09", "obs_o09_sem_segredos", "Zero tokens ou chaves hardcoded no código", "limpo" if not repo["segredo_hardcoded"] else "alerta", "limpo", not repo["segredo_hardcoded"],
          "Varredura estática em busca de chaves literais.", "Previne vazamento em código compartilhado.", "Ler todas as chaves de `.env`.", 2)
    c.add("O09", "obs_o09_bind_local", "Bind restrito a `127.0.0.1` + sem eval/SQL inseguro", "limpo" if (not repo["bind_publico"] and not repo["padrao_perigoso"] and not repo["sql_concat_suspeito"]) else "revisar", "limpo", (not repo["bind_publico"]) and (not repo["padrao_perigoso"]) and (not repo["sql_concat_suspeito"]),
          "Protege a porta `:8091` na rede local e evita RCE/SQLi.", "Blindagem básica exigida pela Égide.", "Usar `127.0.0.1` no servidor Flask e SQL parametrizado.", 3)
    c.add("O09", "obs_o09_egide_limpa", "Zero vulnerabilidades altas/críticas na Égide", ctx["eg_del"], "= 0", ctx["eg_del"] == 0,
          "Auditorias `bandit`/`pip-audit` sem pendências críticas.", "Mantém dependências Python atualizadas e seguras.", "Corrigir pacotes apontados pela 🛡️ Égide.", 3)
    c.add("O09", "obs_o09_catalogo", "Tabelas `documentos` e `fila_tarefas` no Catálogo", len(ctx["cat_cfg"].get("tables") or []), ">= 2", len(ctx["cat_cfg"].get("tables") or []) >= 2,
          "Mapeamento oficial das tabelas para o OpenMetadata.", "Garante visibilidade completa de dados no ecossistema.", "Declarar ambas as tabelas em `catalog.tables`.", 2)
    c.add("O09", "obs_o09_rate_limit", "Rate limits declarados e disco protegido", "sim" if (ctx["ai_cfg"].get("max_calls_per_min") and ctx["disk_cfg"]) else "falta rate limit" if ctx["disk_cfg"] else "falta disk.archive", "sim", bool(ctx["ai_cfg"].get("max_calls_per_min") and ctx["disk_cfg"]),
          "Controle de rajadas na Fila IA e política de arquivamento em disco.", "Evita saturação da fila ou SSD por lotes de notas.", "Declarar `ai.max_calls_per_min` e `disk.archive` no manifesto.", 3)
    c.add("O09", "obs_o09_docs_agents", "Regras de agentes (`AGENTS.md` / `docs/`) presentes", "sim" if repo["tem_agents_doc"] else "não", "sim", repo["tem_agents_doc"],
          "Documentação de restrições e comandos para orientar LLMs.", "Impede violações arquiteturais durante patches automáticos.", "Criar `AGENTS.md` objetivo na raiz do projeto.", 3)

    # ---------------- O10: Flask `:8091`, `/semideus` & Dédalo (10) ----------------
    p8091 = porta_aberta(8091) or bool((jobs_map.get("com.flose.obsidian-flask") or {}).get("pid"))
    t8091 = talos_apps.desligado("com.flose.obsidian-flask")
    c.add("O10", "obs_o10_flask_8091", "Servidor Flask `:8091` online", "desligado pelo Talos" if t8091 else "online" if p8091 else "offline", "online", p8091 or t8091,
          "Aplicação web principal em execução na porta `8091`.", "Disponibiliza o grafo 2D/3D e o assistente Dédalo ao vivo.", "Subir `launchctl kickstart gui/$(id -u)/com.flose.obsidian-flask`.", 1)
    c.add("O10", "obs_o10_app_py", "Entrypoint `app.py` + blueprint `/semideus`", "sim" if (_tem(pasta, "app.py") and _tem(pasta, "semideus_blueprint.py")) else "não", "sim", _tem(pasta, "app.py") and _tem(pasta, "semideus_blueprint.py"),
          "Integração nativa de Dédalo como Blueprint dentro do Flask.", "Unifica UI do grafo e assistente Semideus no mesmo endereço.", "Registrar `semideus_blueprint` no Flask `app.py`.", 2)
    c.add("O10", "obs_o10_health", "Endpoint `/health` + manifesto 4/4 completos", "sim" if (repo["tem_health_code"] and len([k for k in ("description", "owner", "repo_path", "jira_epic") if ctx["manifest"].get(k)]) == 4) else "parcial", "sim", repo["tem_health_code"] and len([k for k in ("description", "owner", "repo_path", "jira_epic") if ctx["manifest"].get(k)]) == 4,
          "Monitoramento objetivo de saúde e metadados completos.", "Permite ao Argos auditar disponibilidade sem falsos positivos.", "Manter `/health` retornando JSON `{ok: true}`.", 2)
    c.add("O10", "obs_o10_manifest_arq", "Arquivo `gateway.app.json` versionado", "sim" if repo["tem_manifest_file"] else "não", "sim", repo["tem_manifest_file"],
          "Contrato oficial do Gateway salvo junto ao código.", "Garante re-registro idempotente a qualquer momento.", "Versionar `gateway.app.json` na raiz.", 2)
    c.add("O10", "obs_o10_venv", "Ambiente `.venv` + dependências prontas", "sim" if (repo["tem_venv"] and repo["tem_deps"]) else "não", "sim", repo["tem_venv"] and repo["tem_deps"],
          "Venv Python isolada pronta para rodar Flask e pytest.", "Evita conflitos de versão no Mac.", "Manter `.venv` atualizado com `requirements.txt`.", 1)
    c.add("O10", "obs_o10_tests", "Testes automatizados + `conftest.py`", f"{repo['test_files']} arquivo(s)", ">= 3 arquivos", repo["test_files"] >= 3,
          "Cobertura pytest sobre parsing, grafo, blueprint e rotas.", "Garante que melhorias da Esteira não quebrem o serviço.", "Expandir testes em `tests/` incluindo `conftest.py`.", 3, warn=(repo["test_files"] >= 1))
    erros_s = int(saude_s.get("erros_ativos") or 0)
    c.add("O10", "obs_o10_zero_erros", "Zero erros ativos detectados por Dédalo", erros_s, "= 0", erros_s == 0,
          "Saúde ao vivo reportada agora pelo Semideus Dédalo.", "Erros ativos requerem autocura ou card SDD.", "Rodar Diagnosticar & Tratar se houver erro ativo.", 4)
    c.add("O10", "obs_o10_vigilia_chat", "Vigília 24/7 + histórico de chat com Dédalo", f"{'ativa' if ctx['vig_ok'] else 'parada'} · {ctx['chat_n']} msgs", "ativa", ctx["vig_ok"] and ctx["chat_n"] >= 1,
          "Worker contínuo vigiando a app + canal conversacional validado.", "Permite diagnosticar e pedir milagres a qualquer hora.", "Enviar uma consulta ou checagem no chat de Dédalo.", 3, warn=ctx["vig_ok"])
    c.add("O10", "obs_o10_n1_n2", "Autonomia N1 (>=50%) e zero críticas N2", f"N1 {ctx['taxa_n1']}% · crit {ctx['del_crit']}", "N1>=50% · crit=0", ctx["taxa_n1"] >= 50.0 and ctx["del_crit"] == 0 and ctx["del_ab"] <= 2,
          "Capacidade de autocura sem acumular pendências no N2.", "Mantém o Conselho N2 enxuto e estratégico.", "Resolver eventuais delegações abertas para `obsidian-graph`.", 4)
    nota_slos = float(slos_s.get("nota_slos_pct") if slos_s.get("nota_slos_pct") is not None else 100.0)
    c.add("O10", "obs_o10_slos_arma", "SLOs de Dédalo, Playbook & Arma saudáveis", f"SLOs {nota_slos}% · {ctx['arma_semi'].get('modelo') or '-'}", ">= 80%", nota_slos >= 80.0 and bool(ctx["pb_semi"]) and not ctx["arma_semi"].get("em_quarentena"),
          "Metas verdes + manual `.md` ativo + arma aprovada na Arena.", "Garante cards SDD nota alta e diagnósticos rápidos.", "Manter playbook e arma calibrados no Prometeu.", 3)

    return fechar_resultado("obsidian-graph", DIMENSOES_OBSIDIAN, c.itens, ctx, persistir=persistir)
