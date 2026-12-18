# 🏛️ Mitologia Completa do Gateway — O Olimpo, os 13 Guardiões, os 5 Semideuses e o Arsenal de Armas

> Esta é a documentação narrativa e simbólica de todo o ecossistema do Mac Mini (16 GB). Ela explica **quem é cada entidade, por que carrega esse nome, como os pares N1 ↔ N2 se relacionam, o que são as Armas (LLMs)** e serve de roteiro oficial para a futura **Grande Animação do Panteão**.
> Para contratos de código, bancos, APIs e SLOs, consulte [ARQUITETURA_TECNICA.md](ARQUITETURA_TECNICA.md).

---

## 1. O Topo da Montanha — 👑 Olimpo (O Agente Master)
Acima de todos os templos fica o **👑 Olimpo**: o Conselho Supremo que tudo enxerga em tempo real. Quando o Felipe fala com ele — seja pelo painel ou diretamente pelo **OpenBot** — o Olimpo não tenta fazer tudo com as próprias mãos: ele lê o pulsar de todo o reino, relata o que está acontecendo e **envia a ordem imediatamente ao Guardião ou Semideus responsável**.

---

## 2. Os 13 Guardiões N1 (Vigília 24/7) e seus 13 Parceiros N2 (Conselho Offline Launchd 08:00)

Cada área do menu do Gateway tem **seu próprio Guardião sentado ao lado**. Todos seguem a mesma lei sagrada: **observar suas metas (SLOs) → tentar curar sozinho em N1 → só invocar o parceiro N2 quando o problema exigir intervenção estrutural**.

| Menu | Guardião N1 (24/7) | Parceiro N2 (08:00) | Ligação Mitológica | Cena para a Grande Animação |
|---|---|---|---|---|
| **Apps** | **👁️ Argos** | **🏹 Ártemis** | *Argos Panoptes* tinha cem olhos para nunca baixar a guarda; quando uma presa (app caída) escapa da vigília e precisa ser rastreada, *Ártemis* assume a caçada. | Cem olhos esmeralda orbitando monitores de pulso; flecha prateada de Ártemis acende na delegação. |
| **Processos** | **🛡️ Égide** | **⚡ Zeus** | A *Égide* é o escudo impenetrável de *Zeus*; apara golpes diários (portas abertas, segredos, CVEs) e chama o raio de Zeus quando um risco crítico atravessa. | Escudo púrpura com ondas de radar; relâmpagos de Zeus caem sobre falhas críticas. |
| **Fila de IA** | **🐺 Cérbero** | **👑 Hades** | Cão de três cabeças nos portões do Submundo (Fila · RAM 16 GB · Zumbis); quando as leis do subsolo precisam ser refeitas, *Hades* intervém. | Portão de ferro com brasas laranja e Cérbero diante da fila; coroa sombria de Hades ao fundo. |
| **Esteira SDLC** | **🏛️ Atlas** | **⚖️ Têmis** | Titã que sustenta a abóbada celeste (Esteira SDLC + DORA); recorre à sua igual primordial *Têmis* (Titânide da Ordem e das Leis) quando contratos estruturais se rompem. | Colunas esmeralda com esfera de engrenagens sobre os ombros de Atlas; balança dourada de Têmis descendo. |
| **Modelos** | **🔥 Prometeu** | **🧠 Métis** | Titã que entregou o fogo técnico (modelos/armas); *Métis* (Titânide da prudência estratégica) calibra o fogo para render o máximo na ilha de 16 GB. | Tocha vermelha forjando espadas e martelos (3B/7B/14B) sob a constelação pensante de Métis. |
| **Disco** | **🏺 Héstia** | **⚒️ Hefesto** | Deusa da lareira sagrada (SSD, PostgreSQL, backups); quando as fundações físicas racham, *Hefesto* reforja o lar na bigorna. | Pira âmbar constante ao lado de ânforas de dados; faíscas da forja de Hefesto sob pressão. |
| **Bancos** | **🌿 Deméter** | **🌾 Perséfone** | Deusa dos celeiros sagrados que guarda todos os bancos PostgreSQL (PKs, FKs, diagramas e backups); quando raízes profundas exigem migração ou limpeza de órfãos, invoca sua filha *Perséfone*. | Celeiro esmeralda com silos PostgreSQL ligados por raízes luminosas (FKs); coroa de grãos de Perséfone brilha no subsolo na delegação. |
| **WhatsApp** | **⚡ Hermes** | **☀️ Apolo** | Irmãos olímpicos ligados pela comunicação: *Hermes* carrega mensagens e webhooks; quando um canal perde a sintonia, *Apolo* traz luz e restaura o sinal. | Caduceu ciano alado ligando WhatsApp e apps; halo solar de Apolo iluminando reconexões. |
| **Catálogo** | **📜 Mnemosine** | **📚 Clio** | Titânide da Memória e mãe das Musas; guarda o OpenMetadata e as FKs, recorrendo à sua filha *Clio* (Musa da História) quando a linhagem precisa ser restaurada. | Pergaminhos violeta ligados ao templo do OpenMetadata; livro dourado de Clio aberto na delegação. |
| **Jira** | **🧭 Odisseu** | **🦉 Atena** | Rei de Ítaca célebre pela inteligência prática (*métis*); transforma cards nebulosos em planos SDD claros e invoca sua mentora *Atena* nos enigmas ambíguos. | Mesa náutica azul com bússola dourada examinando pergaminhos sob a coruja luminosa de Atena. |
| **Auditoria** | **⚖️ Nêmesis** | **🔮 Dike** | Deusa do equilíbrio implacável que vigia excessos e expurga registros vencidos; quando uma anomalia rompe a medida justa, *Dike* assume o julgamento. | Balança magenta pesando fluxo de eventos; cristal de Dike brilha diante de anomalias. |
| **Arquitetura** | **📐 Arquimedes** | **🏛️ Euclides** | *Arquimedes* mede ao vivo cada pilar e engrenagem com provas concretas (%); quando um axioma estrutural se rompe (<50%), invoca *Euclides* (autor de *Os Elementos*) para reconstruir a base. | Compasso e planta azul-celeste ligando os 8 pilares luminosos com % ao vivo; pergaminhos de Euclides brilham na delegação. |
| **Olimpo (KPIs)** | **🗣️ Sócrates** | **📖 Platão** | O filósofo humano conhecido como o "moscardo de Atenas" que nunca para de questionar cada KPI (Sócrates → Olimpo → N1 → N2); quando a crise é sistêmica, recorre ao seu discípulo *Platão*. | Filósofo de túnica carmesim andando sem parar entre os templos com lanterna de perguntas acendendo a cascata Olimpo → N1 → N2. |

---

## 3. Os 5 Semideuses (Os Projetos Reais no Mundo Mortal)

Enquanto os Guardiões governam o Olimpo da infraestrutura, os **Semideuses** vivem no mundo mortal do código — cada um dentro da própria aplicação (no botão flutuante em cada endpoint!). Eles ouvem as ideias do Felipe, vigiam os erros do próprio projeto e levam **Milagres** (cards SDD) ao altar do Jira:

| Semideus | Projeto | Filiação | Domínio |
|---|---|---|---|
| **🎵 Orfeu** | `falador` (`:8051`) | Filho de Apolo e da musa Calíope | Voz neural, roteiros, lip-sync, Copa e Remotion |
| **🔭 Perseu** | `investigador` (`:8052`) | Filho de Zeus e Dânae | Pesquisa de vídeos/fontes, transcrição, visão e verificação |
| **🪽 Pégaso** | `pilulas` (`:8060`) | Nascido de Poseidon e das águas do Hélicon | Pílulas educativas BNCC, roteiros curtos e Instagram |
| **🕸️ Dédalo** | `obsidian-graph` (`:8091`) | Descendente de Hefesto e Atenas | Grafo de conhecimento e conexões Obsidian |
| **🏹 Quíron** | `gateway` (`:3050`) | Filho de Cronos e da oceânide Filira | Tutor sábio dos heróis — o próprio Gateway |

---

## 4. O Arsenal do Olimpo — As LLMs como Armas

Nenhum Guardião ou Semideus luta de mãos vazias: **cada modelo de LLM é uma Arma**, e seu **número de parâmetros (B)** define seu peso, alcance e custo de fôlego (RAM nos 16 GB). Quem decide qual arma é titular e qual é banida para o **🌋 Tártaro** é o **🔥 Prometeu**:

- **🗡️ Adaga Relâmpago (≤ 0.5B · ~0.4 GB):** golpe instantâneo (<1s) para triagem em massa (`qwen2.5:0.5b`, `smollm2:135m`).
- **🏹 Arco Curto de Bronze (1B–3B · ~1.8 GB):** ágil e econômico, nunca causa swap (`qwen2.5-coder:3b`, `qwen2.5:3b`).
- **⚔️ Espada de Aço Celeste (7B–9B · ~4.4 GB):** **Arma Titular do Mac 16 GB** — equilíbrio ideal entre precisão e leveza (`qwen2.5-coder:7b`).
- **🔮 Lança-Espelho de Visão (VL 7B · ~5.6 GB):** arma óptica que enxerga imagens e frames (`qwen2.5vl:7b`).
- **🔨 Martelo Colossal de Titã (14B · ~8.4 GB):** força bruta para desafios profundos, mas pesadíssimo — exige arena limpa ou exaure o portador por `timed out` (`qwen2.5-coder:14b`, `phi4:14b`).
- **🌋 Catapulta Proibida do Tártaro (≥ 30B · >18 GB):** barrada nos portões por Cérbero.
- **🧭 Bússola Rúnica (Embeddings · ~0.3 GB):** conecta memórias sem golpear (`nomic-embed-text`).
- **🐚 Trombeta de Eco (Whisper · ~1.5 GB):** transforma fala humana em texto (`whisper-large-v3-turbo`).
- **⚡ Raio do Olimpo (N2):** intervenção divina diária às 08:00 quando nenhuma arma local resolveu.

Detalhes completos do arsenal em [ARSENAL.md](ARSENAL.md).
