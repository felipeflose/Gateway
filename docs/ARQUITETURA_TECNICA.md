# 📐 Documentação Técnica — Arquitetura do Gateway, 13 Guardiões, Sócrates, Arena, Bancos, Semideuses e N2 Offline

> Este documento é a referência técnica completa do sistema. Para o contexto narrativo/simbólico e cenas de animação, consulte [MITOLOGIA.md](MITOLOGIA.md).

## 1. Organização 1-para-1 do Menu (`gateway/panel.html`)
Cada tela operacional do Gateway possui seu Guardião autônomo posicionado imediatamente ao lado:

| Tela | Módulo Core | Guardião ao Lado | Módulo Guardião | Parceiro N2 |
|---|---|---|---|---|
| `Visão geral` | `gateway/main.py` | `👑 Olimpo` + `🗣️ Sócrates` | `olimpo.py` + `socrates.py` | Platão / Conselho N2 |
| `⚡ Panteão` | `gateway/panteao.py` | `⚔️ Semideuses` | `gateway/semideuses.py` | Todos os pares |
| `🏛️ Arquitetura` | `gateway/arquimedes.py` | `📐 Arquimedes` | `gateway/arquimedes.py` | Euclides |
| `Apps` | `gateway/registry.py` | `👁️ Argos` | `gateway/argos.py` | Ártemis |
| `Processos` | `gateway/procs.py` | `🛡️ Égide` | `gateway/egide.py` | Zeus |
| `Fila de IA` | `gateway/ai_queue.py` | `🐺 Cérbero` | `gateway/cerbero.py` | Hades |
| `Esteira SDLC` | repo `sdlc` (`~/sdlc/sdlc/sdlc_agente.py`) | `🏛️ Atlas` | `gateway/atlas.py` | Têmis |
| `Modelos` | `gateway/model_cards.py` | `🔥 Prometeu` | `gateway/prometeu.py` | Métis |
| `Disco` | `gateway/disco.py` | `🏺 Héstia` | `gateway/hestia.py` | Hefesto |
| `🗄️ Bancos` | `gateway/dba.py` + `backup.py` | `🌿 Deméter` | `gateway/demeter.py` | Perséfone |
| `WhatsApp` | `gateway/whatsapp.py` | `⚡ Hermes` | `gateway/hermes.py` | Apolo |
| `Catálogo` | `gateway/catalog.py` | `📜 Mnemosine` | `gateway/mnemosine.py` | Clio |
| `Jira` | `gateway/jira.py` | `🧭 Odisseu` | `gateway/odisseu.py` | Atena |
| `Auditoria` | `gateway/audit.py` | `⚖️ Nêmesis` | `gateway/nemesis.py` | Dike |

## 2. Leis de Engenharia e Contrato de Dados (PostgreSQL `gateway_db`)
1. **IA exclusivamente pela Fila:** toda chamada de LLM de qualquer Guardião, Semideus ou Olimpo passa por `ai_queue.get_queue().submit(...)` via `panteao.pedir_llm` / `atlas.pedir_llm`.
2. **Estado no PostgreSQL com FKs (`gateway/db.py`):**
   - `atlas_ocorrencias` (`app → apps`, `modelo → modelos`)
   - `atlas_delegacoes` (`app → apps`, `erro_id → atlas_ocorrencias`) — fila unificada de delegações N2 (`origem` ∈ `atlas | cerbero | odisseu | hestia | egide | hermes | prometeu | argos | mnemosine | nemesis | arquimedes | demeter | socrates | olimpo | semideus`)
   - `prometeu_provas` (`model → modelos`) — boletim da Arena nas 6 funções (`triagem_json`, `codigo_patch`, `sdd_spec`, `sql_dados`, `devsecops`, `juiz_kpi`)
   - `socrates_interrogatorios` (`app → apps`, `modelo → modelos`) — histórico da cadeia `Sócrates → Olimpo → N1 → N2`
   - `cerbero_acoes` (`app → apps`)
   - `odisseu_cards` (`app → apps`, `modelo → modelos`)
   - `panteao_acoes` (`app → apps`, `modelo → modelos`)
   - `semideuses_chat` (`app → apps`, `modelo → modelos`) e `semideuses_milagres` (`app → apps`)
   - `olimpo_conversas` (`modelo → modelos`)
3. **Motor Unificado de Metas / SLOs (`gateway/panteao.py`):**
   - `slo(...)`, `avaliar_slos(...)` e `cuidar_slos(...)` implementam controle em malha fechada:
     **(1) Medir SLOs → (2) Executar autocura N1 → (3) Reavaliar SLOs → (4) Só delegar ao N2 se crítico persistir.**
   - **Cérbero vigia 6 SLOs oficiais da Fila de IA:** Taxa de Sucesso 24h (`>= 85%`), Taxa de Timeout 24h (`<= 10%`), Espera p95 (`<= 180s`), Latência Média (`<= 90s`), Profundidade & Bloqueios RAM (`<= 6` e `0`), Margem RAM & Swap 16 GB (`>= 4.5 GB` e Swap `<= 2.0 GB`).
   - **Gestão de Memória 16 GB (`macmem.py` + `cerbero.py`):** `macmem.cabe()` penaliza swap ≥ 2 GB e bloqueia modelos > 5 GB com swap ≥ 4.5 GB; Cérbero executa anti-2-modelos, ejeção preventiva e kill seguro de `ollama runner` / `llama-server` órfãos.
4. **Escolha Dinâmica de Armas por Agente & Manuais `.md` (`gateway/arsenal.py` + `gateway/prometeu.py` + `gateway/playbooks.py`):**
   - Cada um dos 14 agentes (12 Guardiões + Olimpo + Semideuses) tem perfil tático próprio (`PERFIS_ARMAS_AGENTE`: faixa ideal, `num_ctx`, `temperature`, preferência de armas) e um Manual Operacional versionado em `docs/playbooks/<agente>.md`.
   - Toda chamada em `panteao.pedir_llm()` passa por `prometeu.preparar_combate(agente, prompt)`, que escolhe a melhor arma saudável para aquele agente e injeta automaticamente seu `.md` (com checklist, regras anti-delegação N2 e contrato JSON estrito).
   - Quando a arma está saudável mas o agente delega `>= 40%` para N2, o Prometeu diagnostica `melhorar_md` e reforça o `.md` automaticamente (ou via `POST /v1/admin/prometeu/playbooks/{agente}/refinar`) antes de culpar o modelo.
   - Rotas de gestão: `GET /v1/prometeu/matriz`, `GET/PUT /v1/admin/prometeu/playbooks/{agente}`, `POST /v1/admin/prometeu/playbooks/{agente}/refinar` e `POST /v1/admin/prometeu/armas/{agente}`.

## 3. Semideuses embutidos nos Endpoints Existentes das Apps
- Gateway expõe `/v1/meu-semideus`, `/chat`, `/milagre`, `/diagnosticar`, `/html`, `/widget.js` autenticados via `Bearer <GATEWAY_TOKEN>` de cada app (nunca `ADMIN_TOKEN`).
- Cada app injeta `<script src="/api/semideus/widget.js" defer></script>` na sua página principal já existente:
  - Investigador `http://127.0.0.1:8052/` · Obsidian `http://127.0.0.1:8091/` · Falador `http://127.0.0.1:8051/` · Pílulas `http://127.0.0.1:8060/` · Gateway `http://127.0.0.1:3050/#semideuses`.

## 4. Integração OpenBot ↔ 👑 Olimpo (Agente Master)
- **APIs no Gateway (`gateway/olimpo_painel.py`):**
  - `GET /v1/olimpo/status` — panorama completo + `resumo_texto` (leitura pública local).
  - `GET /v1/arsenal` — inventário de armas e titular ativo.
  - `GET /v1/admin/olimpo` · `POST /v1/admin/olimpo/comando` · `POST /v1/admin/olimpo/limpar-chat` (requer `ADMIN_TOKEN`).
- **Workspace OpenBot:** `/Users/felipeflose/OpenBot/Agents/olimpo-master/` (`AGENTS.md`, `olimpo_cli.py`, `.agents/skills/olimpo-master/SKILL.md`) + skill global `~/.agents/skills/olimpo-master/SKILL.md`.
- **Roteamento:** comandos diretos (ex.: *"libera memória"*, *"ver erros do investigador"*, *"calibrar modelos"*) executam via classificador determinístico instantâneo; pedidos abertos usam LLM local (P1) para escolher o Guardião, Semideus ou delegação N2 correta.

## 5. Arquitetura Viva (`GET /v1/arquitetura`) & Conselho N2 Offline (`com.flose.panteao-n2`)
- **Validação objetiva dos 8 pilares (`gateway/arquimedes.py`):** calcula `score_pct` real para cada camada (Comando Olimpo, 5 Semideuses, Fila IA/16 GB, Esteira SDLC/Jira, Defesa/Auditoria, Dados/Catálogo, Mensageria/Apps e Conselho N2) e `score_arquitetura_pct` global, renderizado em SVG interativo na aba `🏛️ Arquitetura`.
- **N2 disponível mesmo com `agy` fechado:** macOS LaunchAgent `~/Library/LaunchAgents/com.flose.panteao-n2.plist` (08:00 diário) executa `scripts/rodar_n2.sh` com `agy --print --print-timeout 25m --dangerously-skip-permissions`. Status ao vivo em `GET /v1/panteao/n2-status` e disparo manual em `POST /v1/admin/panteao/chamar-n2`.

## 6. Observabilidade Prometheus (`GET /v1/sdlc/metricas/prometheus`)
Exporta DORA (5 métricas), `arquitetura_score_pct`, `bancos_saude_pct`, eficiência Atlas/Odisseu/Cérbero (incluindo os 6 SLOs da fila), métricas dos 12 Guardiões (`<agente>_nota_slos_pct`, `solucao_pct`, `delegacao_n2_pct`, `solucao_n2_pct`) e Semideuses (`semideuses_*`).
