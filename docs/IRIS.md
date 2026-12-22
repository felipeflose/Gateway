# 🌈 Íris — Mensageira Externa (Muse) & Prioridade Total no Panteão

## Visão Geral
A **🌈 Íris** representa a mensageira externa do ecossistema (Muse, no WhatsApp do Felipe). Ela **não roda execução de código no Mac Mini** nem commita código de produção: traduz pedidos do Felipe em cards no Jira (`KAN`), acompanha cada card prioritário com **Odisseu + Zeus + Esteira SDLC** e reporta avanços/resultados pelo WhatsApp.

- **Épico guarda-chuva atual:** `KAN-2397` (`[Íris] Melhorias básicas do ecossistema (mensageira externa)`)
- **Label de prioridade:** `iris/prioridade-total`
- **Label de execução:** `sdlc/<app>/pronto-para-ia` (ex.: `sdlc/falador/pronto-para-ia`, `sdlc/gateway/pronto-para-ia`)
- **Prioridade inicial conhecida:** `KAN-2373` (falador) e `KAN-2356` (gateway), nessa ordem no topo da fila.

## Regras Operacionais
1. Todo card/épico com `iris/prioridade-total` entra acima do backlog normal no **🧭 Odisseu** (e na Esteira SDLC), furando fila.
2. O Odisseu varre o Jira (`JQL_IRIS`) em **toda rodada**, sem esperar o fim da fila antiga nem pular card sem comentário oficial.
3. **⚡ Zeus** confirma a prioridade máxima automaticamente (`confirmar_prioridade_iris`). Só rebaixa diante de conflito crítico de segurança (Égide/regex) ou SLO crítico estourado (RAM crítica, SSD <10 GB, Fila de IA colapsada), registrando comentário `[Zeus]` no card.
4. Ao assumir o card, o Odisseu comenta no Jira que assumiu com **plano em 1 linha**. Ao concluir etapa/entrega, Odisseu/Esteira comenta o resultado e move o status no Jira.
5. **SLA de 1 ciclo:** nenhum card com `iris/prioridade-total` fica mais de 1 ciclo do Odisseu sem comentário de assumido ou rebaixamento justificado pelo Zeus.

## 4 SLOs & 100 Métricas Exclusivas (`IRI-001`..`IRI-100`)
- **Módulo de métricas:** [`gateway/iris_metricas.py`](../gateway/iris_metricas.py)
- **Persistência:** `agente_maturidade` e `agente_maturidade_hist` (`agente='iris'`), mais tabela relacional `iris_cards` (`PRIMARY KEY card_key`, `FOREIGN KEY (app) REFERENCES apps(name)`).
- **10 Dimensões (10 métricas cada):**
  - `IR01`: Descoberta & Varredura Íris
  - `IR02`: Ordenação & Fura-Fila Odisseu
  - `IR03`: Confirmação & Autoridade Zeus
  - `IR04`: Contrato Duplo & Rótulos SDLC
  - `IR05`: SLA 1 Ciclo & Comentários Jira
  - `IR06`: Esteira SDLC & Entregas Íris
  - `IR07`: Fronteira Muse Externa & Segurança
  - `IR08`: Fila de IA, Armas & Diagnóstico
  - `IR09`: Observabilidade, SLOs & Tab
  - `IR10`: Banco, N2 & Governança Geral

## Rotas HTTP
- `GET /iris` -> Redireciona para `/#iris`
- `GET /v1/iris` / `GET /v1/admin/iris` -> Estado completo, cards ordenados, SLOs, diagnóstico e 100 métricas
- `GET /v1/iris/maturidade` / `GET /v1/admin/iris/maturidade` -> 100 métricas + histórico
- `POST /v1/admin/iris/maturidade/recalcular` -> Força recálculo imediato das 100 métricas
- `GET /v1/resultados` / `GET /v1/admin/resultados` -> Métricas de resultado de todos os semideuses (ver `METRICAS_RESULTADO.md`)
- `GET /v1/resultados/{app}` -> Só as de um semideus (ex.: `falador`)
- `POST /v1/admin/iris/rodar` -> Sincroniza Jira e dispara despacho no topo do Odisseu
- `POST /v1/admin/iris/diagnosticar` -> Gera diagnóstico via Fila de IA + playbook
- `POST /v1/admin/iris/pausar` / `POST /v1/admin/iris/retomar` -> Controle do worker
- `POST /v1/admin/iris/cards/{card_key}/reavaliar` -> Libera card para reavaliação imediata

## Enxoval N1 -> N2 -> N3
- **N1 (Local — Íris + Odisseu + Zeus + Esteira):** varredura Jira, confirmação Zeus, comentário de assumido + plano 1 linha, refinamento SDD P1 e entrega na esteira local.
- **N2 (`atlas_delegacoes`, `origem='iris'` ou `'odisseu'`):** acionado quando o card está ambíguo sem app/spec resolvíveis em N1 ou quando a LLM local falha.
- **N3 (`claude-code`):** apenas via trava rigorosa quando N1+N2 falham ou requerem ajuste estrutural fora da esteira.
