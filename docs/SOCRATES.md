# 🗣️ Sócrates ↔ 📖 Platão — O Moscardo de Atenas (Questionador Incansável de KPIs)

## Contexto Histórico & Mitológico
- **🗣️ Sócrates (N1 — Filósofo Humano Incansável 24/7):** Na *Apologia de Platão*, Sócrates se descreveu como o **"moscardo de Atenas"** — o humano mais incômodo e insistente da Antiguidade, que não deixava a cidade nem os deuses dormirem tranquilos, andando pela praça sem parar perguntando *"Por quê?"* até forçar todos a se ajustarem.
- **📖 Platão (N2 — Arquiteto da República Ideal):** Discípulo de Sócrates que transformava seus questionamentos em reformas estruturais duradouras. Quando múltiplos KPIs permanecem críticos cronicamente mesmo após a cobrança em cascata, Sócrates escala a reforma sistêmica para **📖 Platão**.
- **Cena para a Grande Animação:** Filósofo humano de túnica carmesim andando sem parar entre os templos com uma lanterna de perguntas, acendendo setas luminosas que correm do **👑 Olimpo** até cada **Guardião N1** e destes até seus **Parceiros N2**.

## A Cadeia Socrática (Nunca Para!)
A cada **5 minutos** (`SOCRATES_INTERVALO=300`), Sócrates:
1. Lê **TODOS os KPIs** do ecossistema (12 Guardiões + 5 Semideuses + Conselho N2).
2. Usa uma **LLM pequena dedicada** (`funcao: "juiz_kpi"`, faixa `0.5B–3B`, `num_ctx: 2048`, `temperature: 0.0`, Manual [socrates.md](playbooks/socrates.md)) — calibrada na Arena do **🔥 Prometeu** só para julgar se o KPI está **`BOM` | `ATENCAO` | `RUIM`** e formular uma pergunta direta. (Se a fila estiver cheia, usa o julgador determinístico para **nunca parar**.)
3. **🗣️ Sócrates → 👑 Olimpo (`olimpo.responder_socrates`):** envia a cobrança ao Olimpo.
4. **👑 Olimpo → Guardião N1 / Semideus:** o Olimpo cobra o dono da métrica para rodar autocura imediatamente.
5. **Guardião N1 → Parceiro N2:** se o KPI melhorou, fecha como `resolvido_n1`; se continuou fora da meta, o próprio N1 cobra seu Parceiro N2 na fila `atlas_delegacoes`.
6. Tudo fica gravado na tabela PostgreSQL `socrates_interrogatorios` (com FKs para `apps` e `modelos`) e exibido ao vivo na aba **🗣️ Sócrates**.

## Endpoints
- `GET /v1/panteao/socrates` — estado completo, 4 SLOs, todos os KPIs e últimos interrogatórios.
- `GET /v1/socrates/interrogatorios` — histórico público dos interrogatórios em cascata.
- `POST /v1/admin/socrates/interrogar` — dispara uma rodada de cobrança em cascata agora.
