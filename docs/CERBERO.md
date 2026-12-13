# Cérbero — Guardião Autônomo da Fila de IA, Memória e Processos Zumbis

- **Parceiro N2:** **👑 Hades** *(Senhor das Profundezas da Infraestrutura)* · **Ver:** [PANTEAO.md](PANTEAO.md)
- **Contexto histórico:** Cão de três cabeças guardião das portas do Submundo (aqui: Fila de IA, RAM 16 GB e Processos Zumbis); quando o próprio reino das profundezas precisa ser reordenado, **Hades** intervém no N2.

> Agente residente no Gateway (`gateway/cerbero.py`) que patrulha a **Fila de IA**, a **Memória (16 GB)** e os **Processos Zumbis** a cada 30 segundos para manter o Mac andando sem travamentos.

## Divisão de papéis no Gateway
- **🐺 Cérbero:** guarda os portões da **Fila de IA**, da **RAM/Ollama** e dos **processos zumbis** (autonomia operacional 24/7 em milissegundos, sem depender da fila destravada para agir).
- **🏛️ Atlas:** sustenta a **Esteira SDLC** (cards, specs, modelos, segurança e métricas DORA).
- **Agente N2 (rotina diária 08:00):** atua na fila compartilhada `atlas_delegacoes` (filtrável por `origem = 'atlas' | 'cerbero'`), implementando correções estruturais e marcando como concluídas.

## Autonomia do Cérbero
1. **Gestão da Fila de IA (`destravar_fila`, `limpar_zumbis_fila`):**
   - Destrava tarefas presas em `waiting_memory` assim que há RAM livre e acorda o worker da fila.
   - Remove tarefas internas duplicadas (`atlas`/`sdlc`/`cerbero`) e tarefas zumbis expiradas (> 30 min).
   - Limpa tarefas órfãs `running`/`queued` no PostgreSQL que não existem mais na fila em memória.
   - Cancela tarefas ativas travadas sem progresso em `ao_vivo` há > 20 min.
2. **Gestão de Memória (16 GB RAM) e Reservas (`liberar_reservas_expiradas`, `gerir_memoria_ram`):**
   - Fecha reservas em `modelo_reservas` já vencidas (`ate < now`).
   - Ejeta modelos ociosos do Ollama sob pressão de RAM (`nivel >= AVISO` ou `< 3,5 GB` livres com fila ociosa) e mede a RAM liberada.
   - Delega automaticamente ao N2 quando swap >= 6 GB ou pressão crítica persistente.
3. **Kill seguro de processos zumbis (`cacar_processos_zumbis`):**
   - Lista branca estrita: workers duplicados (`scripts/sdlc_autonomo.py`), `pytest` preso em worktree `~/.sdlc/` (> 20 min), `ollama run` órfão (> 30 min), ou processos rodando em worktree já apagado.
   - **Nunca mata** processos protegidos (`gateway.main`, `com.flose.*`, `postgres`, `ollama serve`, `whatsapp`, `openmetadata`, `Falador:8051`, `launchd`, `WindowServer`).
4. **Diagnóstico IA (P0) e Delegação N2:**
   - Quando taxa de falha 24h da fila passa de 25% ou sob pressão crítica de memória, delega automaticamente para `atlas_delegacoes` (`origem='cerbero'`).
   - Botão **💡 Diagnosticar (IA P0)** aciona LLM local pela fila oficial (`priority=0`) para análise profunda de infraestrutura.

## Métricas de controle (`metricas_controle` + Prometheus `cerbero_*`)
- **Saúde da Fila (%)** (`saude_fila_pct`)
- **Taxa de sucesso 24h da Fila (%)** e **Espera média (s)**
- **Autocura do Cérbero (%)** (`autocura_cerbero_pct`)
- **Delegação → N2 (%)** (`delegacao_n2_pct`) e **% Solução do N2** (`solucao_n2_pct`)
- **Zumbis eliminados** (processos + tarefas), **Travamentos destravados** e **RAM liberada (GB)**

## Onde aparece no HTML do Gateway
- **Aba dedicada `🐺 Cérbero`** (`http://127.0.0.1:3050/#cerbero`, atualização ao vivo a cada 2s) com controles manuais, banner ao vivo, métricas de controle, delegações N2 e histórico de ações.
- **Atalhos na aba `Fila de IA`** (`🐺 Cérbero` e `🧹 Destravar & limpar zumbis`).
- **Filtro `cerbero` na aba `Auditoria`.**

## Endpoints (`gateway/cerbero_painel.py`)
- `GET /v1/cerbero` e `GET /v1/admin/cerbero`
- `POST /v1/admin/cerbero/rodar`, `/limpar-zumbis`, `/liberar-ram`, `/diagnosticar`, `/pausar`, `/retomar`, `/delegar`

## Arquivos
- `gateway/cerbero.py`, `gateway/cerbero_painel.py`, `gateway/ai_queue.py`, `gateway/db.py`, `gateway/panel.html`, `tests/test_cerbero.py`
