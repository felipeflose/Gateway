# ⚡ Panteão do Gateway — Os 7 Guardiões N1 e seus 7 Parceiros N2

> Arquitetura viva de agentes autônomos do Mac Mini (16 GB): cada **Guardião N1** opera 24/7 com automação determinística segura + **LLM local pela fila oficial de IA**, e quando encontra um desafio estrutural delega para seu **Parceiro N2** na fila diária unificada (`atlas_delegacoes`).

## Mapa Completo do Panteão

| Guardião N1 (Local 24/7) | Domínio | Prio IA | Parceiro N2 (Diário 08:00) | Ligação Mitológica | Cor |
|---|---|---|---|---|---|
| **🐺 Cérbero** | Fila de IA, RAM 16 GB e Zumbis | P0 | **👑 Hades** | Cérbero vigia os portões do Submundo; Hades reordena as leis das profundezas quando o reino trava. | `#f97316` |
| **🧭 Odisseu** | Entrada / Cards do Jira (SDLC) | P2 | **🦉 Atena** | Atena é a mentora direta de Odisseu na *Odisseia*, guiando-o quando o enigma do card é ambíguo. | `#38bdf8` |
| **🏛️ Atlas** | Execução da Esteira SDLC & DORA | P0 | **⚖️ Têmis** | Titânide primordial da Ordem e das Leis; quando um contrato estrutural da esteira se rompe, Têmis restabelece a ordem. | `#34d399` |
| **🏺 Héstia** | Disco (SSD), PostgreSQL & Backups | P3 | **⚒️ Hefesto** | Héstia mantém a chama sagrada do lar; Hefesto reforja as fundações físicas quando racham. | `#f59e0b` |
| **🛡️ Égide** | Segurança DevSecOps, SBOM & Portas | P3 | **⚡ Zeus** | A Égide é o escudo invencível de Zeus; ela apara os golpes diários e Zeus responde com o raio corretivo. | `#a855f7` |
| **⚡ Hermes** | WhatsApp, Webhooks & Saúde das Apps | P3 | **☀️ Apolo** | Irmãos olímpicos: Hermes leva as mensagens; quando o canal cala, Apolo traz clareza e restaura o sinal. | `#06b6d4` |
| **🔥 Prometeu** | Modelos Locais, Escada & Benchmarks | P4 | **🧠 Métis** | Prometeu trouxe o fogo técnico; Métis (a prudência estratégica) calibra o fogo nos 16 GB. | `#ef4444` |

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

## Documentos Individuais
- [CERBERO.md](CERBERO.md) · [ODISSEU.md](ODISSEU.md) · [ATLAS.md](ATLAS.md) · [HESTIA.md](HESTIA.md) · [EGIDE.md](EGIDE.md) · [HERMES.md](HERMES.md) · [PROMETEU.md](PROMETEU.md) · [SEMIDEUSES.md](SEMIDEUSES.md)

## Endpoints Unificados (`gateway/panteao_painel.py`)
- `GET /v1/panteao` / `GET /v1/admin/panteao` — snapshot ao vivo dos 7 pares + 5 Semideuses + delegações globais.
- `GET /v1/panteao/{agente}` — detalhe completo de um guardião específico.
- `POST /v1/admin/panteao/{agente}/rodar` | `/diagnosticar` | `/pausar` | `/retomar`.
