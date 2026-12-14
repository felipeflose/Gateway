# 🏛️ Manual Completo do Sistema — Ecossistema Gateway & Panteão

> **Guia mestre técnico e operacional** de tudo o que este ecossistema faz, como cada camada funciona passo a passo, como os agentes se comunicam e como operar tudo no dia a dia num **Mac Mini de 16 GB de RAM**.
>
> Para a visão simbólica/narrativa e cenas de animação, consulte também [MITOLOGIA.md](MITOLOGIA.md). Para fichas individuais de cada guardião, consulte os arquivos listados na Seção 9.

---

## Sumário

1. [Visão Geral Executiva](#1-visão-geral-executiva)
2. [Arquitetura em 8 Pilares](#2-arquitetura-em-8-pilares)
3. [Leis Inegociáveis de Engenharia](#3-leis-inegociáveis-de-engenharia)
4. [Os 6 Grandes Fluxos Ponta a Ponta](#4-os-6-grandes-fluxos-ponta-a-ponta)
5. [O Panteão Completo: Olimpo, 13 Guardiões N1↔N2 e Manuais `.md`](#5-o-panteão-completo-olimpo-13-guardiões-n1n2-e-manuais-md)
6. [As 5 Aplicações (Semideuses) e Seus Endpoints](#6-as-5-aplicações-semideuses-e-seus-endpoints)
7. [Sistema de Maturidade 0 a 5 (100 Métricas Reais por Semideus)](#7-sistema-de-maturidade-0-a-5-100-métricas-reais-por-semideus)
8. [Camada de Dados, Armazenamento, Segurança e Auditoria](#8-camada-de-dados-armazenamento-segurança-e-auditoria)
9. [Painel Web (`:3050`), Central Ao Vivo, APIs REST e Operação 24/7](#9-painel-web-3050-central-ao-vivo-apis-rest-e-operação-247)

---

## 1. Visão Geral Executiva

O **Gateway** (`http://127.0.0.1:3050`, pasta `~/Gateway`) é o cérebro operacional que unifica, protege e automatiza todas as aplicações do Mac Mini de **16 GB de RAM** e SSD interno de **228 GB**.

Em vez de cada projeto rodar solto — chamando modelos de IA ao mesmo tempo e travando a memória, gravando estado em arquivos JSON isolados, quebrando sem aviso ou gerando código sem validação — o sistema impõe uma arquitetura única com quatro papéis claros:

1. **Camada Mortal (5 Semideuses nas Aplicações):** Cada aplicação real do Mac possui um assistente embutido em `/semideus` (**Orfeu** no Falador, **Perseu** no Investigador, **Pégaso** no Pílulas, **Dédalo** no Obsidian Graph e **Quíron** no próprio Gateway). Eles conversam com o usuário, diagnosticam falhas em tempo real, transformam ideias vagas em cards bem especificados no Jira e medem **100 métricas reais** de maturidade (`0` a `5`).
2. **Camada Divina N1 (13 Guardiões 24/7 + Fila Única de IA):** Guardiões autônomos monitoram cada subsistema em malha fechada (medir → tentar autocura → reavaliar → só escalar se persistir). Toda inferência com LLM local passa obrigatoriamente pela **Fila Única de IA (`gateway/ai_queue.py`)** sob proteção de RAM/Swap (`macmem.py`), com **🐺 Cérbero** na guarda e **🔥 Prometeu** escolhendo a melhor "arma" (modelo local calibrado na Arena) armazenada no volume externo **`/Volumes/Opa`**.
3. **Esteira Autônoma de Código (🧭 Odisseu + 🏛️ Atlas + SDLC):** Nenhum pedido entra cru em produção. **Odisseu** varre todos os cards do Jira desde `KAN-1` (paginação completa via `nextPageToken`) e exige especificação estruturada (SDD). A **Esteira SDLC** executa as entregas em `git worktree` isolado, roda testes automatizados + segurança, faz merge/commit e publica métricas **DORA**.
4. **Camada Superior N2 (👑 Olimpo + 🗣️ Sócrates + Conselho N2 Offline):**
   - **🗣️ Sócrates** não descansa enquanto houver KPI ruim: ele questiona continuamente (**P5**, micro-modelo `qwen2.5:0.5b` / `1.5b` com guarda de fluxo do Cérbero) todos os SLOs, modelos fora do Arsenal, notas antigas da Arena e Maturidade abaixo do Nível 4.
   - **👑 Olimpo** centraliza o comando para o Painel Web e para o **OpenBot**, respondendo ao Sócrates e despachando ações para o Guardião ou Semideus certo.
   - **Conselho N2 Offline (`com.flose.panteao-n2`):** Roda diariamente às **08:00** (ou pelo botão **Chamar N2**), mesmo com o editor `agy` fechado, resolvendo apenas as pendências estruturais que realmente escaparam do N1 e da Esteira.

---

## 2. Arquitetura em 8 Pilares

O Guardião **📐 Arquimedes** (`gateway/arquimedes.py`) audita continuamente a infraestrutura inteira por meio de **8 pilares objetivos**, com nota de `0%` a `100%` (`GET /v1/arquitetura`):

```mermaid
flowchart TB
    OP["Operador (Painel :3050 · WhatsApp · OpenBot)"] --> OL["1. Comando Master (👑 Olimpo + 🗣️ Sócrates)"]
    OL --> SD["2. Camada Mortal (5 Semideuses + 100 Métricas / app)"]
    SD --> JIRA["4. Portão Jira (🧭 Odisseu) & Esteira SDLC (🏛️ Atlas)"]
    OL --> P1["13 Guardiões N1 (24/7)"]
    SD --> FILA["3. Fila Única de IA · 16 GB RAM · 🔥 Prometeu + 🐺 Cérbero"]
    P1 --> FILA
    JIRA --> FILA
    FILA --> VOL["/Volumes/Opa (Modelos Ollama Externos)"]
    P1 --> DEF["5. Defesa & Auditoria (🛡️ Égide + ⚖️ Nêmesis)"]
    P1 --> DAD["6. 6 Bancos PostgreSQL (🌿 Deméter) + 🏺 Héstia + 📜 Mnemosine"]
    P1 --> MSG["7. WhatsApp (⚡ Hermes) + Pulso das Apps (👁️ Argos)"]
    P1 -. Escala só se N1 + Esteira falharem .-> N2["8. Conselho N2 Offline (launchd 08:00 · 13 Parceiros)"]
    SD -. "Só após tentativa N1" .-> N2
```

| # | Pilar (`id`) | O que valida na prática | Estado medido ao vivo |
|---|---|---|---|
| 1 | `comando_olimpo` | Saúde do `olimpo.py`, integração OpenBot (`olimpo-master`), histórico de conversas no PG e loop contínuo do Sócrates | **100.0%** (5/5 checks) |
| 2 | `semideuses_apps` | Existência e vigília 24/7 dos 5 Semideuses, rotas `/semideus` nas apps e geração de cards SDD | **75.0%** (4 checks) |
| 3 | `fila_ia_arsenal` | Fila Única ativa, saúde do Cérbero, proteção de 16 GB RAM/Swap, Arsenal Prometeu e Arena >= 75% | **80.0%** (5 checks) |
| 4 | `esteira_jira` | Conexão Jira com paginação completa, auditoria SDD do Odisseu, Esteira SDLC e métricas DORA no Atlas | **75.0%** (4 checks) |
| 5 | `defesa_auditoria` | Portas restritas a `127.0.0.1`, Bandit/pip-audit pela Égide, SBOMs gerados e taxa de erro/retenção na Nêmesis | **50.0%** (4 checks) |
| 6 | `dados_catalogo` | Saúde dos 6 bancos PostgreSQL (`Deméter`), FKs, backups diários no Drive (`03:30`), `/Volumes/Opa` (`Héstia`) e OpenMetadata (`Mnemosine`) | **100.0%** (6/6 checks) |
| 7 | `mensageria_apps` | Webhooks sem falhas, outbox WhatsApp sem mensagens mortas (`Hermes`) e pulso online das apps (`Argos`) | **75.0%** (4 checks) |
| 8 | `conselho_n2` | Plist `com.flose.panteao-n2` carregado, script `scripts/rodar_n2.sh` executável, CLI `agy` disponível e fila N2 controlada | **100.0%** (4/4 checks) |

> **Nota global da arquitetura medida ao vivo:** **`81.9%`** (`4/8` pilares em nível verde >= 80%).

---

## 3. Leis Inegociáveis de Engenharia

Estas regras estruturam todo o código do Gateway e dos projetos conectados:

1. **IA Exclusivamente pela Fila Única (`gateway/ai_queue.py` + `gateway_client.py`):** Nenhuma aplicação ou agente pode chamar o Ollama diretamente na porta `11434`. Toda chamada entra com prioridade `P0` a `P5` na fila serializada, respeitando reserva de RAM (`macmem.py`), bloqueio de swap crítico (`>= 4.5 GB`) e regra **anti-2-modelos** na memória de 16 GB.
2. **Estado Persistido no PostgreSQL com Chaves Estrangeiras (`gateway/db.py`):** O banco oficial do ecossistema é o PostgreSQL 16 (`gateway_db`, com **36 tabelas** e **35 Foreign Keys** declaradas em `db.FKS`). Toda tabela filha com `app`, `model` ou `erro_id` liga-se à tabela pai (`apps`, `modelos`, `atlas_ocorrencias`). Linhas-pai nunca são apagadas: apps descontinuadas recebem `status = 'removida'`.
3. **Armazenamento no SSD vs. `/Volumes/Opa` vs. Google Drive:**
   - Código-fonte e bancos ativos ficam no SSD interno;
   - Modelos pesados do Ollama ficam no pendrive **`/Volumes/Opa/ollama_models`** (`~/.ollama/models` é symlink para o volume externo — **57 GB totais**, evitando lotar o SSD interno);
   - Mídias pesadas e backups diários do PostgreSQL (03:30) vão para o **Google Drive** e passam por conferência automática com `pg_restore --list`.
4. **Ciclo Fechado de Autocura (N1 → Esteira → N2):** Nenhum agente pode delegar um problema ao Conselho N2 na primeira falha. Primeiro executa autocura determinística em **N1**; se exigir alteração de código em app, abre card SDD para a **Esteira SDLC**; só após esgotar N1 + Esteira registra delegação deduplicada por `(origem, alvo)` em `atlas_delegacoes`.
5. **Segurança DevSecOps por Padrão:** Serviços escutam exclusivamente em `127.0.0.1` (nunca `0.0.0.0`), tokens vivem apenas em `.env` protegidos por `.gitignore`, todas as queries SQL usam parâmetros ligados e as entregas passam por `bandit` + `detect-secrets`.
6. **Deploy Seguro no Intervalo:** Reinícios do serviço e deploys do Falador (`:8051`) ou do Gateway aguardam intervalo ocioso (`scripts/deploy_no_intervalo.sh` / `reiniciar_ocioso.py`) sem matar renderizações ou provas em andamento.
7. **Isolamento entre Sessões e Worktrees:** Múltiplas sessões e a própria Esteira trabalham em worktrees isolados; alterações não commitadas de outra sessão nunca são sobrescritas e nenhum código é enviado com `git push` sem pedido explícito do operador.

---

## 4. Os 6 Grandes Fluxos Ponta a Ponta

### Fluxo 1 — Da Ideia Vaga ao Código em Produção (Semideus → Odisseu → Esteira SDLC → DORA)

```mermaid
sequenceDiagram
    actor U as Operador
    participant S as Semideus (/semideus)
    participant Q as Fila Única IA (P1)
    participant O as 🧭 Odisseu (P2)
    participant J as Jira (Épicos KAN-*)
    participant A as 🏛️ Atlas & Esteira (P0)

    U->>S: Escreve pedido em linguagem natural (até vago)
    S->>Q: Monta contexto do projeto + playbook semideus.md
    Q-->>S: Retorna rascunho SDD (Pedido, Arquivos, Aceite, O QUE, PASSOS)
    S->>O: Pré-audita nota SDD (0–100)
    U->>S: Clica "✨ Pedir Milagre"
    S->>J: Cria card sob o épico da app (labels: app, sdlc, pronto-para-ia)
    O->>J: Varre TODOS os cards via nextPageToken (desde KAN-1)
    O->>O: Avalia SDD (>= 85 OK; < 85 reescreve via Fila IA)
    A->>J: Busca card pronto-para-ia, cria git worktree e aplica patch
    A->>A: Roda testes + Bandit/segurança; se OK faz merge/commit e mede DORA
```

**O que acontece em cada etapa:**
- O operador pode abrir `/semideus` dentro da própria aplicação ou usar a aba **⚔️ Semideuses** no Gateway (`:3050`).
- O Semideus injeta as regras reais do repositório (`AGENTS.md`), a saúde atual da app e o manual `docs/playbooks/semideus.md`.
- Se o usuário clicar em **"Pedir Milagre"**, o card nasce no Jira já estruturado. Mesmo cards criados manualmente no Jira entram na ronda contínua do **🧭 Odisseu** (`gateway/odisseu.py`), que usa paginação completa (`Jira.buscar_todos()` com `nextPageToken`, ordem `KAN-1` em diante) para que nenhum card antigo ou novo fique invisível.
- A **Esteira SDLC** executa um card por vez em worktree isolado, valida o comando de testes do manifesto (`sdlc.testes`), mede as **5 métricas DORA** (Deployment Frequency, Change Lead Time, MTTR, Change Fail Rate, Deployment Rework Rate) e, em caso de erro de execução, entrega para **🏛️ Atlas** diagnosticar.

---

### Fluxo 2 — Fila Única de IA, Memória 16 GB e Arsenal do Prometeu

```mermaid
flowchart LR
    C["Chamador (App / Guardião / Esteira / Sócrates)"] -->|"P0..P5 + model='auto'"| R["Roteador Prometeu (por tarefa)"]
    R -->|"Injeta docs/playbooks/agente.md"| M["macmem.py (RAM livre + Swap)"]
    M -->|"Cabe na RAM 16 GB"| W["Worker Serializado (1 modelo ativo por vez)"]
    W -->|"Ollama em /Volumes/Opa"| O["Resposta + Telemetria (ai_tasks + ai_usage)"]
    C2["🐺 Cérbero (60s / P0)"] -. "Mata zumbis · Destrava >20m · Ejeta RAM" .-> W
    AR["🔥 Prometeu (Arena P5)"] -. "6 Provas >= 75% · Quarentena < 75%" .-> R
```

**Prioridades oficiais da Fila Única de IA (`gateway/ai_queue.py`):**
- **`P0` (Máxima):** `🏛️ Atlas` (emergências da Esteira), `🐺 Cérbero` (guarda da fila).
- **`P1` (Alta):** `👑 Olimpo`, `⚔️ Semideuses` (chat em tempo real com operador), `sdlc` interativo.
- **`P2` (Média-Alta):** `🧭 Odisseu` (refino de cards do Jira).
- **`P3` (Normal):** Apps em produção (`falador`, `investigador`, `pilulas`, `obsidian-graph`) e demais Guardiões (`Héstia`, `Égide`, `Hermes`, `Argos`, `Mnemosine`, `Nêmesis`, `Arquimedes`, `Deméter`).
- **`P4` (Baixa):** `🔥 Prometeu` (treinos/calibração), tarefas pesadas em lote.
- **`P5` (Fundo / Ocioso):** **Arena de provas do Prometeu**, fichas técnicas e **🗣️ Sócrates** (usa micro-modelo `qwen2.5:0.5b` / `qwen2.5-coder:1.5b` e **cede/é pausado pelo Cérbero** sempre que houver demanda P0–P3 pressionando a fila ou memória).

**Regra do Prometeu (`gateway/prometeu.py` + `arena_prometeu.py` + `arsenal.py`):**
- Cada modelo recebe um **nome único de arma** por faixa de parâmetros (ex.: *Espada de Aço Celeste · Gemma4 E4B* — sem nomes repetidos).
- Todo modelo candidato passa pelas **6 provas da Arena** (`triagem_json`, `codigo_patch`, `sdd_spec`, `sql_dados`, `devsecops`, `juiz_kpi`). Aprovação exige **nota >= 75%**.
- Modelos aprovados vão para o Arsenal; modelos que falham ou degradam no histórico de 7d/30d são colocados em **quarentena** e substituídos automaticamente. Se a arma é boa mas o agente delega demais ao N2 (`>= 40%`), o Prometeu reforça automaticamente o `.md` do agente (`melhorar_md`).

---

### Fluxo 3 — Autocura em Cascata: N1 → Esteira → Conselho N2 Offline

```mermaid
flowchart TD
    D["Incidente / SLO Vermelho"] --> N1["Passo 1: Guardião ou Semideus tenta Autocura N1"]
    N1 -->|"Resolveu"| OK["Registra em panteao_acoes (status='autocura')"]
    N1 -->|"Precisa mudar código da app"| EST["Passo 2: Cria card SDD na Esteira SDLC (Jira + pronto-para-ia)"]
    EST -->|"Card entrou na fila"| WAIT["Acompanha na tabela semideuses_milagres"]
    N1 -->|"Falha estrutural / N1 + Esteira esgotados"| DEL["Passo 3: Registra delegação em atlas_delegacoes (deduplicada por origem+alvo)"]
    DEL --> CONS["Passo 4: Conselho N2 (com.flose.panteao-n2 diário às 08:00 ou botão Chamar N2)"]
    CONS -->|"scripts/rodar_n2.sh -> agy --print (até 25 min)"| RES["Aplica correção, roda pytest e marca status='concluida'"]
```

- **Deduplicação ativa (`gateway/atlas.py`):** delegações repetidas com o mesmo `(origem, alvo)` atualizam a pendência aberta existente em vez de inundar a fila N2.
- **Independência da IDE:** `~/Library/LaunchAgents/com.flose.panteao-n2.plist` executa todo dia às **08:00** com o comando `agy --print --print-timeout 25m --dangerously-skip-permissions`, permitindo que o N2 trabalhe mesmo com a janela gráfica fechada.

---

### Fluxo 4 — Cobrança Ininterrupta do Sócrates (🗣️ Sócrates → 👑 Olimpo → Agentes)

1. A cada **60 segundos**, **🗣️ Sócrates** (`gateway/socrates.py`) lê **todos os KPIs** do sistema:
   - Todos os SLOs dos **12 outros Guardiões**;
   - Todos os SLOs + **Maturidade 0–5 (`semideus:{app}:maturidade`)** dos **5 Semideuses**;
   - Fila do **Conselho N2** (`conselho_n2:pendencias`);
   - **Auditoria completa de modelos contra o Prometeu:** modelos no catálogo/arsenal que ainda não viraram arma equipada, armas com nota `< 75%` na Arena e modelos com taxa de sucesso `< 75%` no histórico de 7d/30d.
2. Sócrates passa pela **Fila Única de IA (`P5`)** usando o menor modelo possível (`qwen2.5:0.5b`), com guarda de fluxo do Cérbero (`_cerbero_permite_socrates()`): se a fila estiver congestionada ou com pressão de memória, o Cérbero barra temporariamente, mas Sócrates retorna no ciclo seguinte assim que o fluxo alivia.
3. Ele não possui limite diário de perguntas enquanto houver dúvida aberta: registra cada interrogação em `socrates_interrogatorios`, o **👑 Olimpo** responde acionando N1 / Esteira / Prometeu / N2, e Sócrates só entra em repouso quando **100% dos KPIs estiverem no verde**.

---

### Fluxo 5 — Sistema de Maturidade 0 a 5 (100 Métricas por Semideus)

Desenvolvido em `gateway/maturidade_semideuses.py` com persistência em PostgreSQL (`semideus_maturidade` e `semideus_maturidade_hist`):
- Cada Semideus é auditado objetivamente em **exatas 100 métricas (`M001–M100`)**, organizadas em **10 dimensões × 10 métricas**.
- Cada métrica devolve o valor real medido, a meta, `ok` (`1.0 pt`), `warn` (`0.5 pt`) ou `bad` (`0.0 pt`), e três textos em Português claro: **O que é**, **Por que importa** e **Como subir de nível**.
- A pontuação final (`0.0%–100.0%`) define o **Nível de Maturidade de 0 a 5** (ver Seção 7).
- O resultado aparece:
  1. Nos cartões e no **Explorador Interativo das 100 Métricas** na aba **⚔️ Semideuses**;
  2. No chat de cada Semideus (perguntar *"qual minha maturidade?"* responde instantaneamente com nível, pior dimensão e top alavancas);
  3. Na **Central Ao Vivo (`#aovivo`)**;
  4. Como KPI oficial cobrado pelo **🗣️ Sócrates** quando o Semideus estiver abaixo do **Nível 4 (75%)**.

---

### Fluxo 6 — Comando Unificado (Painel Web + OpenBot + WhatsApp)

- **Painel Web (`http://127.0.0.1:3050`):** 30 abas em pares lógicos (**Tela Operacional ↔ Guardião responsável ao lado**).
- **OpenBot (`olimpo-master`):** `/Users/felipeflose/OpenBot/Agents/olimpo-master/` conecta-se via API ao **👑 Olimpo**, permitindo consultar tudo ao vivo ou enviar comandos pelo terminal/chat usando o router de intenções determinístico + LLM local.
- **WhatsApp (`gateway/whatsapp.py` + ⚡ Hermes):** Gateway mantém sessão WhatsApp em daemon próprio (`com.flose.gateway-whatsapp`), roteia mensagens de grupos para os webhooks de cada app com outbox persistente (`wa_outbox`), controle de taxa e retry automático.

---

## 5. O Panteão Completo: Olimpo, 13 Guardiões N1↔N2 e Manuais `.md`

Todo agente LLM recebe automaticamente seu manual operacional (`docs/playbooks/<agente>.md`) antes de cada chamada (`prometeu.preparar_combate()`), garantindo formato JSON estrito, checklist de autocura N1 e regra anti-delegação prematura.

| Guardião N1 (24/7) | Módulo | Prio | Domínio & O que Faz em N1 | Parceiro N2 (08:00) | Mitologia |
|---|---|---|---|---|---|
| **👑 Olimpo** | `olimpo.py` | P1 | Agente Master; vê todo o Panteão, responde ao Sócrates e despacha ordens | Conselho N2 | Monte Olimpo — sede do conselho supremo |
| **🐺 Cérbero** | `cerbero.py` | P0 | Guarda da Fila IA e 16 GB RAM; ejeta modelos pesados, mata zumbis, destrava >20m | **👑 Hades** | Cão de 3 cabeças (Fila · RAM · Zumbis) do Submundo |
| **🏛️ Atlas** | `atlas.py` | P0 | Sustenta a Esteira SDLC; diagnostica falhas de cards, valida DORA, deduplica N2 | **⚖️ Têmis** | Titã que sustenta a abóbada; Têmis rege a ordem |
| **🧭 Odisseu** | `odisseu.py` | P2 | Varre todo o Jira (`KAN-1`+), avalia nota SDD (`>=85`), reescreve cards vagos | **🦉 Atena** | Herói engenhoso guiado pela sabedoria de Atena |
| **🏺 Héstia** | `hestia.py` | P3 | Vigia SSD interno e volume `/Volumes/Opa`; limpa arquivos/logs e move pesos | **⚒️ Hefesto** | Guardiã da lareira e da base física do lar |
| **🛡️ Égide** | `egide.py` | P3 | Escudo DevSecOps; checa portas públicas, `bandit`, `detect-secrets` e gera SBOM | **⚡ Zeus** | O escudo impenetrável portado por Zeus |
| **⚡ Hermes** | `hermes.py` | P3 | Mensageiro WhatsApp & Webhooks; reprocessa outbox e webhooks falhos | **☀️ Apolo** | Mensageiro alado dos deuses; Apolo restaura sinais |
| **🔥 Prometeu** | `prometeu.py` | P4 | Fogo das LLMs; treina na Arena (`>=75%`), gerencia Arsenal, quarentena e `.md` | **🧠 Métis** | Trouxe o fogo aos mortais; Métis traz prudência |
| **👁️ Argos** | `argos.py` | P3 | Cem olhos sobre as Apps; verifica `/health`, portas e tenta auto-recuperação | **🏹 Ártemis** | Gigante de 100 olhos; Ártemis caça quedas |
| **📜 Mnemosine** | `mnemosine.py` | P3 | Catálogo OpenMetadata e linhagem de pipelines/tabelas | **📚 Clio** | Titânide da Memória; Clio guarda a história |
| **⚖️ Nêmesis** | `nemesis.py` | P3 | Auditoria completa; calcula taxas de erro, latência não-IA e expurga logs >30d | **🔮 Dike** | Deusa da justa medida; Dike julga desvios graves |
| **📐 Arquimedes** | `arquimedes.py` | P3 | Audita os **8 pilares (%)**, atualiza a **Rede Viva** e vigia o N2 offline | **🏛️ Euclides** | Sábio da medida e geometria estrutural |
| **🌿 Deméter** | `demeter.py` | P3 | Audita os **6 bancos PG**, PKs/FKs/órfãos, gera diagramas ER e vigia backups 03:30 | **🌾 Perséfone** | Deusa das colheitas; Perséfone atua nas profundezas |
| **🗣️ Sócrates** | `socrates.py` | P5 | Questiona KPIs ruins, Arsenal e Maturidade 0–5 em loop infinito via Olimpo | **📖 Platão** | O Moscardo de Atenas que nunca para de questionar |

---

## 6. As 5 Aplicações (Semideuses) e Seus Endpoints

Cada aplicação possui manifesto registrado em `apps` no Gateway, grupo no WhatsApp, banco PostgreSQL próprio e o widget/página **`/semideus`** apontando para `GET/POST /v1/meu-semideus/*` com seu token individual (`Bearer <GATEWAY_TOKEN>`):

| App (`name`) | Semideus | Porta | Pasta Local | Banco PostgreSQL | Épico Jira | Papel Real no Ecossistema |
|---|---|---|---|---|---|---|
| `falador` | **🎵 Orfeu** | `8051` | `~/Falador` | `falador_db` | `KAN-122` | Transforma documentos em vídeos narrados (roteiro LLM, voz, júri, lip-sync, Remotion) e entrega no WhatsApp/Telegram |
| `investigador` | **🔭 Perseu** | `8020` / `8052` | `~/Investigador` | `investigador_db` | `KAN-24` | Análise investigativa de documentos, frames e evidências visuais (`qwen2.5vl:7b`, `whisper`, etc.) com painel próprio |
| `pilulas` | **🪽 Pégaso** | `8060` | `~/Claude Code/Instagram` | `pilulas_db` | `KAN-1529` | Geração e gestão de pílulas de conteúdo e vídeos curtos para Instagram |
| `obsidian-graph` | **🕸️ Dédalo** | `8091` | `~/obsidian_graph_app` | `obsidian_graph_db` | `KAN-108` | Grafo de conhecimento e integração inteligente com Vault do Obsidian (`nomic-embed-text`, `gemma4`) |
| `gateway` | **🏹 Quíron** | `3050` | `~/Gateway` | `gateway_db` | `KAN-1` (Hub) | Hub central: Fila Única IA, Panteão, Esteira SDLC, OpenMetadata/DBA, WhatsApp, Central Ao Vivo e OpenBot |

*(Existe ainda `infra-dados` registrando os daemons PostgreSQL `:5432`, OpenSearch `:9200` e OpenMetadata `:8585`, além do template `esteira-demo` excluído dos rankings de produção.)*

---

## 7. Sistema de Maturidade 0 a 5 (100 Métricas Reais por Semideus)

### Escala de Maturidade (0 a 5)

| Nível | Ícone | Nome | Faixa (%) | Critério Prático |
|---|---|---|---|---|
| **0** | 🌑 | **Embrionário** | `0.0% – 19.9%` | Sem fundação mínima (offline, sem manifesto/testes/banco) |
| **1** | 🌒 | **Inicial** | `20.0% – 39.9%` | App registrada e rodando localmente, ainda com pouca governança |
| **2** | 🌓 | **Gerenciado** | `40.0% – 59.9%` | Integrada ao Gateway (Fila IA, banco, WhatsApp), com lacunas de testes/segurança |
| **3** | 🌔 | **Definido** | `60.0% – 74.9%` | Testes automatizados, SDLC/Odisseu, segurança e banco em padrão repetível |
| **4** | 🌕 | **Controlado** | `75.0% – 89.9%` | Métricas quantitativas no verde, baixa falha de IA/auditoria e dados íntegros |
| **5** | 🌟 | **Otimizado** | `90.0% – 100.0%` | Autonomia N1 plena, zero erros críticos, segurança 100% e governança exemplar |

### As 10 Dimensões (`10 × 10 = 100` métricas · `M001` a `M100`)

1. **`D01` Disponibilidade & Runtime (`M001–M010`):** status `active`, manifesto 4/4, processos declarados, processos online, zero parados, pasta local, venv/runtime, `/semideus` no código, `/health` no código, zero erros ativos.
2. **`D02` Fila Única de IA & Armas (`M011–M020`):** bloco `ai`, uso exclusivo do `gateway_client` (zero Ollama direto na `11434`), sucesso 24h (`>=85%`), sucesso 7d (`>=85%`), timeout 24h (`<=5%`), zero presas >20min, duração média 7d (`<=120s`), espera média 7d (`<=60s`), zero modelos proibidos para 16 GB, `num_ctx` seguro.
3. **`D03` Banco, Integridade & Backups (`M021–M030`):** banco PG próprio ativo, nota Deméter (`>=80%`), zero tabelas sem PK, zero colunas sem FK, zero órfãos, backup conferido no Drive, backup recente (`<=36h`), diagrama ER SVG/PNG, cache hit PG (`>=95%`), tamanho controlado do banco.
4. **`D04` Testes & Qualidade de Código (`M031–M040`):** pasta `tests/`, `>=3` arquivos de teste, razão testes/módulos `>=30%`, `sdlc.testes` configurado, `conftest.py` isolado, testes de API, teste do Semideus/contrato Gateway, média `<=450` linhas/arquivo, sem monolito `>2000` linhas, dependências declaradas.
5. **`D05` Esteira SDLC, Jira & Odisseu (`M041–M050`):** bloco `sdlc` pronto, `jira_epic` oficial, cards auditados no Odisseu, nota SDD média `>=85`, taxa aprovada no Odisseu `>=80%`, zero cards delegados no Odisseu, milagres do Semideus `>=80`, taxa de aprovação na Esteira `>=60%`, zero ocorrências abertas no Atlas, `README.md` + docs/`AGENTS.md`.
6. **`D06` Segurança DevSecOps (`M051–M060`):** zero vulns altas/críticas na Égide, zero segredos/tokens hardcoded ou `.env` no Git, `.gitignore` protegendo `.env`, bind exclusivo em `127.0.0.1`, ausência de `eval`/`shell=True` inseguros, SQL parametrizado, ausência de comandos destrutivos, SBOM pronto, zero eventos `denied` 24h, uso de variáveis de ambiente (`os.getenv`).
7. **`D07` Observabilidade & Auditoria (`M061–M070`):** presença na auditoria (7d), taxa de erro 24h (`<=5%`), taxa de erro 7d (`<=5%`), latência não-IA 24h (`<=2000ms`), pasta `logs/` ou `logging`, logs locais `<=250 MB`, uso da biblioteca `logging`, sem loop repetido de erro (`<5x`), telemetria legível pelo Semideus, correlação via `client_ref`/`task_id`.
8. **`D08` Mensageria, Catálogo & Disco (`M071–M080`):** WhatsApp configurado, zero mensagens mortas no outbox, zero webhooks falhos, bloco `catalog` declarado, tabelas catalogadas no OpenMetadata, política de mídia/Drive, repositório `<=500 MB`, zero lixo `.tmp`/`.bak`, rate limits declarados, zero binários `>50 MB` no código.
9. **`D09` Higiene Git & Governança (`M081–M090`):** Git válido, `README.md`, `AGENTS.md`/docs, atividade nos últimos 30d, histórico `>=5` commits, árvore organizada (`<=10` arquivos sujos), zero conflitos de merge, `gateway.app.json` versionado, scripts de operação/deploy, estrutura modular separando produção e `tests/`.
10. **`D10` Autonomia N1 & Resiliência (`M091–M100`):** identidade mitológica completa, vigília 24/7 ativa, interação operacional no chat, taxa de resolução em N1 (`>=50%`), zero delegações críticas N2, `<=2` delegações N2 abertas, taxa de solução N2 `>=50%`, SLOs do Semideus no verde (`>=80%`), manual `semideus.md` ativo, arma do Prometeu saudável (`>=75%`).

### Snapshot Real Medido Ao Vivo (500 Métricas Calculadas em PostgreSQL)

| Posição | App | Semideus | Nível (0–5) | Nota | Métricas OK | Pior Dimensão Atual | Principal Alavanca para Subir |
|---|---|---|---|---|---|---|---|
| **1º** | `obsidian-graph` | 🕸️ Dédalo | **Nível 4/5** (Controlado) | `89.0%` (`4.45/5.00`) | `89/100` | `D09` Higiene Git (70.0%) | `M012` IA exclusivamente pela Fila do Gateway |
| **2º** | `pilulas` | 🪽 Pégaso | **Nível 4/5** (Controlado) | `86.0%` (`4.30/5.00`) | `85/100` | `D09` Higiene Git (70.0%) | `M003` Processos declarados no manifesto |
| **3º** | `investigador` | 🔭 Perseu | **Nível 4/5** (Controlado) | `83.5%` (`4.17/5.00`) | `82/100` | `D02` Fila Única de IA (65.0%) | `M004` Processos respondendo online |
| **4º** | `gateway` | 🏹 Quíron | **Nível 4/5** (Controlado) | `80.5%` (`4.03/5.00`) | `80/100` | `D05` Esteira & Jira (60.0%) | `M002` Manifesto completo (`gateway.app.json`) |
| **5º** | `falador` | 🎵 Orfeu | **Nível 4/5** (Controlado) | `79.5%` (`3.98/5.00`) | `78/100` | `D03` Banco & Backups (55.0%) | `M004` Processos respondendo online + PK/órfãos |

> **Média do ecossistema ao vivo:** **`83.7%` (Nível 4/5 — Controlado · 500 métricas avaliadas)**.

---

## 8. Camada de Dados, Armazenamento, Segurança e Auditoria

### Bancos PostgreSQL Gerenciados (**🌿 Deméter** · Score Global Atual: `86.7%`)

| Banco | Tamanho | Saúde (`score_pct`) | Observação Real Medida |
|---|---|---|---|
| `investigador_db` | `12.58 MB` | **100.0%** | `9` tabelas, `0` sem PK, `0` órfãos, backup conferido |
| `obsidian_graph_db` | `79.94 MB` | **100.0%** | `2` tabelas, `0` sem PK, `0` órfãos, backup conferido |
| `openmetadata_db` | `3241.45 MB` | **100.0%** | Catálogo OpenMetadata, backup conferido |
| `gateway_db` | `3714.34 MB` | **80.0%** | `36` tabelas, **35 Foreign Keys**, `0` sem PK |
| `pilulas_db` | `7.51 MB` | **80.0%** | Banco próprio criado e backup conferido |
| `falador_db` | `1177.22 MB` | **60.0%** | `78` tabelas, `1` tabela sem PK e `957` registros órfãos legados em saneamento |

- **Backups automáticos:** executam todo dia às **03:30** (`gateway/backup.py`) para o Google Drive (`/Gateway-backups/postgres/YYYY-MM-DD`) e conferem **6/6 bancos (`100%`)** via `pg_restore --list`.
- **Trilha de Auditoria (`audit_events` + ⚖️ Nêmesis):** todo evento HTTP, fila de IA, WhatsApp, webhook, autocura N1/N2 e bloqueio de segurança é registrado com timestamp, app, ação, status e latência (com retenção controlada de 30 dias).

---

## 9. Painel Web (`:3050`), Central Ao Vivo, APIs REST e Operação 24/7

### Organização do Menu Web (`gateway/panel.html`)
- **`📡 Ao Vivo` (`#aovivo`):** Central em Tempo Real (`GET /v1/tempo-real`) mostrando o pulso do Mac Mini, o que está rodando na Fila de IA agora, downloads de modelos no `/Volumes/Opa`, o status ao vivo dos **13 Guardiões + 5 Semideuses** (com nível de maturidade `0–5`), linha do tempo e explicação detalhada de todas as **88 métricas** monitoradas (`o_que_e`, `por_que_importa`, `quem_age`).
- **`Visão geral` ↔ `👑 Olimpo` + `🗣️ Sócrates`:** Resumo do Gateway, comando do Olimpo, questionamentos do Sócrates em cascata.
- **`⚡ Panteão` ↔ `⚔️ Semideuses`:** Grade unificada dos 13 Guardiões ↔ 13 Parceiros N2, fila N2 global, chat com cada Semideus, Ranking de Maturidade **0 a 5** e o **Explorador Interativo das 100 Métricas (`M001–M100`)**.
- **`🏛️ Arquitetura` ↔ `📐 Arquimedes`:** Mapa visual dos **8 pilares (%)** + **🕸️ Rede Viva dos Agentes** (grafo SVG interativo com 16 nós e 14 conexões).
- **`Apps` ↔ `👁️ Argos`** · **`Processos` ↔ `🛡️ Égide`** · **`Fila de IA` ↔ `🐺 Cérbero`** · **`Esteira SDLC` ↔ `🏛️ Atlas`** · **`Modelos` ↔ `🔥 Prometeu`** · **`Disco` ↔ `🏺 Héstia`** · **`🗄️ Bancos` ↔ `🌿 Deméter`** · **`WhatsApp` ↔ `⚡ Hermes`** · **`Catálogo` ↔ `📜 Mnemosine`** · **`Jira` ↔ `🧭 Odisseu`** · **`Auditoria` ↔ `⚖️ Nêmesis`**.

### Mapa dos Principais Endpoints REST (`http://127.0.0.1:3050`)

| Rota | Método | Autenticação | O que Entrega |
|---|---|---|---|
| `/health` | `GET` | Pública | Saúde básica e uptime do Gateway |
| `/v1/tempo-real` | `GET` | Pública | Pulso ao vivo, Fila IA, downloads, agentes e 88 métricas explicadas |
| `/v1/arquitetura` | `GET` | Pública | Nota global e os 8 pilares arquiteturais verificados |
| `/v1/panteao` | `GET` | Pública | Estado dos 13 pares N1↔N2, Semideuses, N2 offline e delegações |
| `/v1/semideuses/maturidade` | `GET` | Pública | Ranking 0–5 de todos os 5 Semideuses (100 métricas/app = 500 total) |
| `/v1/semideuses/{app}/maturidade` | `GET` | Pública | Detalhe completo das 10 dimensões, top alavancas, histórico e 100 métricas do app |
| `/v1/admin/semideuses/maturidade/recalcular` | `POST` | Admin | Recalcula ao vivo as 500 métricas dos 5 Semideuses e grava no PostgreSQL |
| `/v1/meu-semideus` / `/maturidade` / `/chat` / `/milagre` | `GET/POST` | Token da App | API usada pelos endpoints `/semideus` embutidos nas apps |
| `/v1/arsenal` · `/v1/prometeu/matriz` | `GET` | Pública | Armas instaladas no `/Volumes/Opa`, boletim Arena e matriz agente×arma |
| `/v1/bancos/resumo` | `GET` | Pública | Saúde dos 6 bancos PostgreSQL, PK/FK/órfãos e backup diário |
| `/v1/sdlc/metricas/prometheus` | `GET` | Pública | Exportação Prometheus (DORA, Guardiões, Semideuses, Fila IA, Bancos) |
| `/v1/olimpo/status` · `/v1/admin/olimpo/comando` | `GET/POST` | Púb. / Admin | Panorama e comando unificado pelo Painel ou OpenBot |

### Automação Contínua (`~/Library/LaunchAgents/com.flose.*`)

| LaunchAgent | Função |
|---|---|
| `com.flose.gateway.plist` | Servidor principal FastAPI na porta `3050` + todos os loops N1 dos Guardiões e Semideuses |
| `com.flose.gateway-whatsapp.plist` | Bridge Node/WhatsApp conectado ao outbox e webhooks do Gateway |
| `com.flose.panteao-n2.plist` | Rotina diária do **Conselho N2 Offline** às **08:00** (`scripts/rodar_n2.sh` + `agy --print`) |
| `com.flose.falador.plist` + `-autoheal` + `-watchdog` + `-janela-melhoria` | Serviço do Falador (`:8051`), autocura, vigia e janela de melhoria autônoma |
| `com.flose.investigador.plist` + `-painel.plist` | Worker e Painel Web do Investigador (`:8020` / `:8052`) |
| `com.flose.obsidian-flask.plist` | Serviço Flask do Obsidian Graph (`:8091`) |
| `com.flose.openmetadata.plist` | Servidor de catálogo OpenMetadata (`:8585`) |

### Comandos Rápidos do Dia a Dia

```bash
# Verificar saúde e pulso ao vivo
curl -s http://127.0.0.1:3050/health
curl -s http://127.0.0.1:3050/v1/semideuses/maturidade | python3 -m json.tool | head -n 40

# Reiniciar o Gateway com segurança (só usar após checar testes)
launchctl kickstart -k gui/$(id -u)/com.flose.gateway

# Rodar a suíte rápida de validação dos Semideuses e Maturidade
cd ~/Gateway && .venv/bin/python -m pytest -q tests/test_maturidade_semideuses.py tests/test_semideuses.py
```

### Índice da Documentação Complementar (`~/Gateway/docs/`)

- **Guias centrais:** [MITOLOGIA.md](MITOLOGIA.md) · [ARQUITETURA_TECNICA.md](ARQUITETURA_TECNICA.md) · [PANTEAO.md](PANTEAO.md) · [ARSENAL.md](ARSENAL.md) · [OLIMPO.md](OLIMPO.md) · [SEMIDEUSES.md](SEMIDEUSES.md) · [ESTEIRA_SDLC.md](ESTEIRA_SDLC.md)
- **Os 13 Guardiões:** [CERBERO.md](CERBERO.md) · [ODISSEU.md](ODISSEU.md) · [ATLAS.md](ATLAS.md) · [HESTIA.md](HESTIA.md) · [EGIDE.md](EGIDE.md) · [HERMES.md](HERMES.md) · [PROMETEU.md](PROMETEU.md) · [ARGOS.md](ARGOS.md) · [MNEMOSINE.md](MNEMOSINE.md) · [NEMESIS.md](NEMESIS.md) · [ARQUIMEDES.md](ARQUIMEDES.md) · [DEMETER.md](DEMETER.md) · [SOCRATES.md](SOCRATES.md)
