# ⚔️ Os Semideuses — Assistentes dos Projetos Locais

> Na mitologia do Gateway, os **13 Guardiões N1 ↔ 13 Parceiros N2** governam o Olimpo (infraestrutura, fila de IA, segurança e esteira SDLC). Os projetos reais do Mac do Felipe são os **Semideuses**: heróis que vivem no mundo mortal do código, ouvem ideias — mesmo vagas — em um chat interativo e transformam cada desejo em um **Milagre** (card SDD completo no Jira).

## Os 5 Semideuses

| Semideus | App / Projeto | Épico Jira | Filiação Mitológica | Domínio | Cor |
|---|---|---|---|---|---|
| **🎵 Orfeu** | `falador` (`~/Falador`) | `KAN-122` | Filho de Apolo e da musa Calíope | Roteiros por LLM, voz neural, lip-sync, Copa de modelos e Remotion | `#ec4899` |
| **🔭 Perseu** | `investigador` (`~/Investigador`) | `KAN-24` | Filho de Zeus e Dânae | Pesquisa estruturada, coleta de fontes, cruzamento e síntese | `#6366f1` |
| **🪽 Pégaso** | `pilulas` (`~/Claude Code/Instagram`) | `KAN-1529` | Nascido de Poseidon e das águas do Hélicon | Pílulas de conteúdo, roteiros curtos, grade editorial e Instagram | `#f43f5e` |
| **🕸️ Dédalo** | `obsidian-graph` (`~/obsidian_graph_app`) | `KAN-108` | Descendente de Hefesto e da linhagem de Atenas | Grafo de conhecimento, conexões Obsidian e busca semântica | `#14b8a6` |
| **🏹 Quíron** | `gateway` (`~/Gateway`) | `KAN-1` | Filho de Cronos e da oceânide Filira | Plataforma Gateway, fila de IA, WhatsApp, catálogo e Panteão | `#eab308` |

> Qualquer nova app registrada no Gateway com bloco `sdlc` no `gateway.app.json` ganha automaticamente um Semideus padrão e aparece na aba **⚔️ Semideuses**.

## Fluxo Completo (da Prece à Entrega)

```
👤 Felipe (chat na aba ⚔️ Semideuses)
   ↓  ideia vaga ou específica
⚔️ Semideus do Projeto (LLM local via Fila de IA · prioridade P1 · lê arquivos reais + AGENTS.md/README.md)
   ↓  rascunho SDD + pré-auditoria imediata em odisseu.auditar_card() (nota 0–100)
✨ Botão "Pedir Milagre (Criar Card no Jira)"
   ↓  cria card real no épico do projeto com labels [app, "sdlc", "pronto-para-ia"]
🧭 Odisseu (P2) → Esteira SDLC → 🏛️ Atlas (P0) ↔ ⚖️ Têmis (N2)
   ↑  protegidos por 🐺 Cérbero (fila/RAM), 🏺 Héstia, 🛡️ Égide, ⚡ Hermes e 🔥 Prometeu
```

## Roteiro Visual para a Grande Animação

Todos os Semideuses aparecem automaticamente em **`GET /v1/panteao`** (campo `semideuses`) e em **`GET /v1/semideuses`**, com cor, história e `visual_animacao`:

1. **🎵 Orfeu (`falador`):** lira luminosa rosa-dourada emitindo ondas sonoras que viram cenas de vídeo e legendas; ao pedir um milagre, uma nota dourada sobe até a bússola de Odisseu.
2. **🔭 Perseu (`investigador`):** luneta índigo e escudo espelhado refletindo evidências conectadas; ao pedir um milagre, um pergaminho selado voa ao Olimpo.
3. **🪽 Pégaso (`pilulas`):** asas carmim espalhando cápsulas luminosas de conteúdo; ao pedir um milagre, dispara uma centelha alada até o Jira.
4. **🕸️ Dédalo (`obsidian-graph`):** teia turquesa 3D com nós de notas pulsando como estrelas; ao pedir um milagre, um fio dourado sobe até o altar do Jira.
5. **🏹 Quíron (`gateway`):** arco dourado e mapa estelar ligando todos os projetos ao templo central; ao pedir um milagre, uma flecha dourada acende um novo card na esteira.

## Persistência, Segurança e Métricas

- **Banco PostgreSQL (`gateway_db`):**
  - `semideuses_chat` (FKs: `app → apps(name)`, `modelo → modelos(nome)`): histórico de conversas e rascunhos SDD por projeto.
  - `semideuses_milagres` (FK: `app → apps(name)`): registro de cada card criado no Jira, nota prévia do Odisseu e status sincronizado com `sdlc_execucoes` (`enviado_jira` → `em_esteira` → `concluido` / `falhou`).
- **Fila de IA:** todas as respostas do chat usam exclusivamente `panteao.pedir_llm("semideus", ..., prioridade=1)` — nunca chamam o Ollama diretamente.
- **Métricas de controle (JSON + Prometheus):**
  - `semideuses_milagres_total`, `semideuses_nota_odisseu_media`, `semideuses_aprovados_odisseu_pct`, `semideuses_concluidos_esteira_pct`, `semideuses_conversas_total`.

## Autocura, Diagnóstico e Delegação N2

Cada Semideus não apenas conversa no chat: ele também **vigia erros reais** da própria aplicação (lendo `ai_tasks`, `audit_events`, `wa_outbox` e o banco PostgreSQL próprio `<app>_db` em modo `READ ONLY`):
- **Autocura segura (N1):**
  - Em timeouts/pressão na fila de IA ou fila represada → aciona **🐺 Cérbero** para destravar tarefas e aliviar RAM.
  - Em falhas transitórias de `"conexão recusada"` (ex.: reinício do Gateway) → re-enfileira com segurança até 3 jobs via `/jobs/{id}/reprocessar` (quando suportado pela app).
- **Delegação automática ao N2 (`atlas_delegacoes`, `origem='semideus'`):**
  - Quando encontra erro estrutural/recorrente (timeouts repetidos de `num_ctx`/fallback, dependência ausente, disco baixo, fila travada), consulta a LLM local (P1, não-bloqueante), abre delegação para a rotina N2 das 08:00 e publica no chat do Semideus um **rascunho SDD pré-auditado pelo 🧭 Odisseu** pronto para ir ao Jira com 1 clique.
- **Vigilância automática:** roda a cada 10 minutos (`semideuses.start_worker()`) sem poluir a fila de IA, e também sob demanda pelo botão **🩺 Diagnosticar & Tratar** (`POST /api/semideus/diagnosticar`).

## Endpoints (`gateway/semideuses_painel.py`)

### No Gateway (`http://127.0.0.1:3050`)
- `GET /v1/semideuses` / `GET /v1/admin/semideuses` — lista os Semideuses, métricas globais e milagres recentes.
- `GET /v1/admin/semideuses/{app}` — histórico de chat, milagres e status ao vivo do Semideus escolhido.
- `POST /v1/admin/semideuses/{app}/chat` — envia mensagem (`{"mensagem": "..."}`), gera resposta e eventual rascunho SDD pré-auditado.
- `POST /v1/admin/semideuses/{app}/milagre` — cria o card real no Jira (`{"titulo": "...", "descricao": "..."}`).
- `POST /v1/admin/semideuses/{app}/limpar-chat` — limpa o histórico do chat daquela app.
- `GET /v1/meu-semideus` · `/v1/meu-semideus/html` · `POST /v1/meu-semideus/chat` · `/milagre` · `/limpar-chat` — API escopada por app (autenticada via `Bearer <GATEWAY_TOKEN>` da própria aplicação, sem nunca expor `ADMIN_TOKEN`).

### Endpoint `/semideus` direto em cada aplicação
Todas as aplicações expõem `GET /semideus` (chat HTML) e `/api/semideus`, `/api/semideus/chat`, `/api/semideus/milagre`, `/api/semideus/limpar-chat`:

- **🏹 Quíron (Gateway):** `http://127.0.0.1:3050/semideus` (`gateway/semideuses_painel.py`)
- **🎵 Orfeu (Falador):** `http://127.0.0.1:8051/semideus` (`~/Falador/backend/semideus_router.py`)
- **🔭 Perseu (Investigador):** `http://127.0.0.1:8020/semideus` (`~/Investigador/app/semideus_router.py`)
- **🕸️ Dédalo (Obsidian Graph):** `http://127.0.0.1:8091/semideus` (`~/obsidian_graph_app/semideus_blueprint.py`)
- **🪽 Pégaso (Pílulas / Instagram):** `http://127.0.0.1:8061/semideus` (`~/Claude Code/Instagram/semideus_endpoint.py`, WSGI stdlib)
