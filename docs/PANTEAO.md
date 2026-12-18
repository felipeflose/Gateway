# ⚡ Panteão do Gateway — 👑 Olimpo, 13 Guardiões N1 ↔ 13 Parceiros N2, 5 Semideuses e Arsenal

> Documentação completa em duas camadas: **[MITOLOGIA.md](MITOLOGIA.md)** (história, simbolismo, armas e animação) e **[ARQUITETURA_TECNICA.md](ARQUITETURA_TECNICA.md)** (contratos, SLOs, PostgreSQL, APIs e OpenBot).

## Mapa Completo do Panteão (13 Pares — 1 Guardião ao lado de cada item do menu)

| Guardião N1 (Local 24/7) | Domínio | Prio IA | Parceiro N2 (Diário 08:00) | Ligação Mitológica | Cor |
|---|---|---|---|---|---|
| **🐺 Cérbero** | Fila de IA, RAM 16 GB e Zumbis | P0 | **👑 Hades** | Cérbero vigia os portões do Submundo; Hades reordena as leis das profundezas quando o reino trava. | `#f97316` |
| **🧭 Odisseu** | Entrada / Cards do Jira (SDLC) | P2 | **🦉 Atena** | Atena é a mentora direta de Odisseu na *Odisseia*, guiando-o quando o enigma do card é ambíguo. | `#38bdf8` |
| **🏛️ Atlas** | Execução da Esteira SDLC & DORA | P0 | **⚖️ Têmis** | Titânide primordial da Ordem e das Leis; quando um contrato estrutural da esteira se rompe, Têmis restabelece a ordem. | `#34d399` |
| **🏺 Héstia** | Disco (SSD), PostgreSQL & Backups | P3 | **⚒️ Hefesto** | Héstia mantém a chama sagrada do lar; Hefesto reforja as fundações físicas quando racham. | `#f59e0b` |
| **🛡️ Égide** | Segurança DevSecOps, SBOM & Portas | P3 | **⚡ Zeus** | A Égide é o escudo invencível de Zeus; ela apara os golpes diários e Zeus responde com o raio corretivo. | `#a855f7` |
| **⚡ Hermes** | WhatsApp, Webhooks & Saúde das Apps | P3 | **☀️ Apolo** | Irmãos olímpicos: Hermes leva as mensagens; quando o canal cala, Apolo traz clareza e restaura o sinal. | `#06b6d4` |
| **🔥 Prometeu** | Modelos Locais, Armas & Benchmarks | P4 | **🧠 Métis** | Prometeu trouxe o fogo técnico; Métis (a prudência estratégica) calibra o fogo nos 16 GB. | `#ef4444` |
| **👁️ Argos** | Pulso e Saúde das Apps (`Apps`) | P3 | **🏹 Ártemis** | Argos vigia cem olhos sobre as apps; Ártemis rastreia quedas recorrentes até a raiz. | `#10b981` |
| **📜 Mnemosine** | Catálogo OpenMetadata & FKs (`Catálogo`) | P3 | **📚 Clio** | Titânide da Memória e mãe das Musas; Clio restaura a história dos metadados em N2. | `#8b5cf6` |
| **⚖️ Nêmesis** | Auditoria, Erros & Retenção (`Auditoria`) | P3 | **🔮 Dike** | Nêmesis mantém o equilíbrio diário dos registros; Dike julga anomalias estruturais. | `#ec4899` |
| **📐 Arquimedes** | Mapa Arquitetural, Nota `%` & N2 Offline (`Arquitetura`) | P3 | **🏛️ Euclides** | Arquimedes valida cada pilar ao vivo com medidas reais; Euclides reconstrói axiomas estruturais em N2. | `#0ea5e9` |
| **🌿 Deméter** | Bancos PostgreSQL, PK/FK, Órfãos, Diagramas ER & Backups (`Bancos`) | P3 | **🌾 Perséfone** | Deméter guarda os celeiros de dados e backups; Perséfone entra no subsolo para migrações e órfãos em N2. | `#16a34a` |
| **🗣️ Sócrates** | Questionamento Contínuo de KPIs (`Sócrates → Olimpo → N1 → N2`) | P4 | **📖 Platão** | O Moscardo de Atenas que nunca para de cobrar métricas; Platão atua em N2 diante de crises sistêmicas. | `#f43f5e` |

## Roteiro Visual para a Grande Animação do Panteão
O endpoint **`GET /v1/panteao`** entrega em tempo real (sem precisar de login para leitura) o estado, etapa, streaming da fila, métricas (`solucao_pct`, `delegacao_n2_pct`, `solucao_n2_pct`), cor temática e descrição de cena de todos os 7 pares:

1. **Portão da Fila (🐺 Cérbero ↔ 👑 Hades):** portão de ferro negro com brasas laranja; Cérbero de três cabeças (Fila · RAM · Zumbis) acorda quando há pressão ou zumbi; coroa sombria de Hades emerge ao receber delegação.
2. **Mesa das Cartas do Jira (🧭 Odisseu ↔ 🦉 Atena):** cartas náuticas azuis e bússola dourada; pergaminhos do Jira sendo auditados e reescritos; coruja luminosa de Atena pousa quando o card precisa de estratégia N2.
3. **Abóbada da Esteira (🏛️ Atlas ↔ ⚖️ Têmis):** colunas de mármore esmeralda sustentando a esfera de engrenagens SDLC + placar DORA; a balança dourada de Têmis desce para restabelecer as leis quando há delegação estrutural.
4. **Lareira dos Dados (🏺 Héstia ↔ ⚒️ Hefesto):** pira de bronze com chama âmbar ao lado de ânforas do SSD e PostgreSQL; faíscas da bigorna de Hefesto acendem sob pressão de disco/banco.
5. **Torre do Escudo (🛡️ Égide ↔ ⚡ Zeus):** escudo púrpura girando radar de segurança (`bandit`, `detect-secrets`, SBOM); relâmpagos de Zeus caem quando há vulnerabilidade crítica.
6. **Estrada Alada (⚡ Hermes ↔ ☀️ Apolo):** caduceu ciano com asas ligando WhatsApp, Webhooks e Falador 8051; halo solar de Apolo restaura canais silenciosos.
7. **Forja do Fogo Cognitivo (🔥 Prometeu ↔ 🧠 Métis):** tocha vermelha alimentando cristais `3B / 7B / 14B` numa balança sob a constelação pensante de Métis.

## Os 5 Semideuses (Projetos Locais)
Os projetos do Mac (**🎵 Orfeu** / `falador`, **🔭 Perseu** / `investigador`, **🪽 Pégaso** / `pilulas`, **🕸️ Dédalo** / `obsidian-graph` e **🏹 Quíron** / `gateway`) atuam como **Semideuses**: cada um tem um assistente de chat na aba **⚔️ Semideuses** que usa a fila de IA (P1), pré-audita o rascunho no 🧭 Odisseu e cria o card real (**Milagre**) no Jira. Detalhes completos em [SEMIDEUSES.md](SEMIDEUSES.md).

## Documentos Individuais e Guias Principais
- **Guias centrais:** [MITOLOGIA.md](MITOLOGIA.md) · [ARQUITETURA_TECNICA.md](ARQUITETURA_TECNICA.md) · [ARSENAL.md](ARSENAL.md) · [OLIMPO.md](OLIMPO.md) · [SEMIDEUSES.md](SEMIDEUSES.md)
- **Os 13 Guardiões:** [CERBERO.md](CERBERO.md) · [ODISSEU.md](ODISSEU.md) · [ATLAS.md](ATLAS.md) · [HESTIA.md](HESTIA.md) · [EGIDE.md](EGIDE.md) · [HERMES.md](HERMES.md) · [PROMETEU.md](PROMETEU.md) · [ARGOS.md](ARGOS.md) · [MNEMOSINE.md](MNEMOSINE.md) · [NEMESIS.md](NEMESIS.md) · [ARQUIMEDES.md](ARQUIMEDES.md) · [DEMETER.md](DEMETER.md) · [SOCRATES.md](SOCRATES.md)

## Cadeia Oficial & 🌋 Tártaro (`gateway/enxoval.py`, `gateway/tartaro.py`, `gateway/tartaro_metricas.py`)
- **Enxoval N1 -> N2 (`agy`) -> N3 (`claude-code`):**
  - **N1 (Local / Fila IA):** 👑 Olimpo, 13 Guardiões e 5 Semideuses recebem o dossiê vivo do 🌋 Tártaro em cada prompt e delegam exclusivamente para o N2 (`agy`).
  - **N2 (`agy`, `scripts/rodar_n2.sh`):** única camada autorizada a escalar casos insolúveis para o N3 (`claude-code`).
  - **N3 (`claude-code`, `scripts/rodar_n3.sh`):** exclusivo do N2 (`agy`); chamadas diretas do N1 são bloqueadas (HTTP 403) e registradas no Tártaro.
- **🌋 Tártaro (ex-Quarentena) & 700 Métricas:** guarda todo erro completo (`tartaro_erros`), modelos banidos (`tartaro_modelos`), o Dossiê das LLMs ([TARTARO_LLMS.md](TARTARO_LLMS.md)) e **700 métricas** (`TAR-001`..`TAR-700`).

## Endpoints Unificados (`gateway/panteao_painel.py` + `gateway/tartaro_painel.py`)
- `GET /v1/panteao` / `GET /v1/admin/panteao` — snapshot ao vivo dos 13 pares + 5 Semideuses + N2 offline + delegações globais.
- `GET /v1/tartaro` · `GET /v1/tartaro/metricas` · `GET /v1/tartaro/contexto-llms` — erros completos, 700 métricas e dossiê de LLMs.
- `GET /v1/enxoval` · `GET /v1/n3/escalonamentos` · `POST /v1/admin/n3/escalonar` — enxoval completo e fila N3 exclusiva do N2 (`agy`).
- `GET /v1/bancos/resumo` · `GET /v1/admin/bancos/{banco}/diagrama.svg` · `POST /v1/admin/bancos/auditar-todos` — gestão completa dos bancos PostgreSQL.
- `GET /v1/arquitetura` / `GET /v1/admin/arquitetura` — mapa arquitetural + validação `%` dos 8 pilares.
- `GET /v1/panteao/n2-status` · `POST /v1/admin/panteao/chamar-n2` — status e disparo do Conselho N2 offline (`com.flose.panteao-n2`).
- `GET /v1/panteao/{agente}` — detalhe completo de um guardião específico.
- `POST /v1/admin/panteao/{agente}/rodar` | `/diagnosticar` | `/pausar` | `/retomar`.
