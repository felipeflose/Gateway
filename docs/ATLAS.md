# Atlas — Guardião Autônomo da Esteira SDLC

- **Parceira N2:** **⚖️ Têmis** *(Titânide da Ordem, da Justiça e das Leis)* · **Ver:** [PANTEAO.md](PANTEAO.md)
- **Contexto histórico:** Titã que sustenta a abóbada celeste sobre os ombros; quando as leis e contratos estruturais da esteira precisam ser refeitos, Atlas recorre à sua igual primordial **Têmis**, guardiã da ordem cósmica.

> Agente residente no Gateway (`gateway/atlas.py`) que usa LLM local pela **fila oficial de IA com prioridade máxima (`P0`)** para sustentar a esteira SDLC, tratar erros automaticamente e propor melhorias contínuas.

## Missão
- Monitorar continuamente todos os erros e gargalos da esteira SDLC.
- Aplicar **autocura determinística segura** quando o problema é operacional (sem esperar humano nem gastar IA à toa).
- Diagnosticar erros complexos via **LLM local na fila do Gateway (`category="atlas"`, `priority=0`)** — furando a fila sobre tarefas de fundo (`P4/P5`) e acionando preempção (`CEDER_FUNDO`).
- Fechar o ciclo de aprendizado: injeta regras no perfil dos modelos (`sdlc_perfil`), comenta diagnóstico pronto no card do Jira (`🏛️ [Atlas · P0]`) e gera plano de melhorias com base nas 5 métricas DORA.

## O que o Atlas monitora (6 fontes)
1. **Execuções falhas (`sdlc_execucoes`):** cards com status `falhou`, `falhou_seguranca`, `reprovado` ou erro de merge automático.
2. **Demandas bloqueadas (`sdlc_ultima_rodada`):** cards `incompletos` (ex.: sem `Aceite`/`Arquivos`) ou `pulados` (ex.: app sem bloco `sdlc`).
3. **Auditoria (`audit_events`):** eventos do módulo `sdlc` com status diferente de `ok`/`aprovado`/`aplicado` nas últimas 24h.
4. **Falhas recorrentes de modelos (`sdlc_partes`):** modelos errando formato ou testes repetidamente.
5. **Saúde do estado (`sdlc_agora`):** detecta quando a esteira ficou presa em uma etapa há mais de 45 min sem tarefa ativa na fila.
6. **Worktrees órfãos (`~/.sdlc`):** detecta diretórios sem `.git` (corrompidos) ou sobras de cards já aplicados.

## Ações que o Atlas executa
- **Autocura segura (automática, sem risco de perda de dados):**
  - Reseta `sdlc_agora` preso para `parado` quando não há tarefa `sdlc` rodando/enfileirada.
  - Remove worktrees órfãos/corrompidos **estritamente dentro de `~/.sdlc`** e executa `git worktree prune`.
- **Diagnóstico via LLM local (`P0`):**
  - Produz JSON estruturado: `causa_raiz`, `acao_sugerida`, `aviso_modelo`, `melhoria_esteira`, `comentario_jira`.
  - Se houver `aviso_modelo` e modelo envolvido, grava a regra em `sdlc_perfil.avisar(...)` para o coder não repetir o erro.
  - Para cards `KAN-NNN`, publica o diagnóstico no Jira (respeitando idempotência por `erro_id`).
- **Melhoria contínua (`analisar_melhorias`):**
  - Cruza as 5 métricas DORA + resumo SDLC + últimas ocorrências e gera 3 a 5 melhorias priorizadas.

## Regras inegociáveis
- **IA só pela fila do Gateway**, sempre com `priority=0` (`P0`) e `category="atlas"`. Nunca chamar Ollama direto.
- **Estado no PostgreSQL (`gateway_db`):** tabela `atlas_ocorrencias` ligada por FK a `apps(name)` (`fk_atlas_ocorrencias_app`) e `modelos(nome)` (`fk_atlas_ocorrencias_modelo`), além de `kv` (`atlas_estado`, `atlas_melhorias`, `atlas_pausado`) e `audit_events` (`module='atlas'`).
- **Idempotência:** cada erro recebe `erro_id` (SHA-256 curto de `tipo|alvo|resumo`). Erros já tratados/autocura/resolvidos não são reprocessados em loop.
- **Segurança:** nunca apaga dados fora de `~/.sdlc`, nunca altera código de produção sem validação e respeita `ATLAS_MAX_POR_RODADA` para não monopolizar o Mac.

## Onde aparece no HTML do Gateway
- **Aba dedicada `🏛️ Atlas`** em `http://127.0.0.1:3050/#atlas` (`gateway/panel.html`):
  - KPIs: status/worker, prioridade `P0` + modelo local, erros aguardando vs tratados/autocuras e DORA 7d.
  - Controles: **▶ Analisar agora**, **💡 Propor melhorias**, **⏸ Pausar / ▶ Retomar**, e botão **Resolver / Reabrir** por ocorrência.
  - Tabelas: erros aguardando, ocorrências tratadas (causa raiz, ação tomada, melhoria), plano de melhorias e chamadas `P0` na fila de IA.
- **Card resumo na aba `Esteira SDLC`** com atalho direto para o Atlas.
- **Filtro `atlas` na aba `Auditoria`.**

## Endpoints da API (`gateway/atlas_painel.py`)
| Método e rota | Autenticação | Função |
|---|---|---|
| `GET /v1/atlas` | Pública | Snapshot completo (estado, resumo, ocorrências, melhorias, fila P0, DORA) |
| `GET /v1/admin/atlas` | `ADMIN_TOKEN` | Mesmo snapshot (usado pelo painel HTML) |
| `POST /v1/admin/atlas/rodar` | `ADMIN_TOKEN` | Dispara rodada imediata (`?sync=1` síncrono, `?forcar=1` reanalisa) |
| `POST /v1/admin/atlas/melhorias` | `ADMIN_TOKEN` | Gera novas melhorias da esteira via LLM local P0 (`?sync=1` síncrono) |
| `POST /v1/admin/atlas/pausar` | `ADMIN_TOKEN` | Pausa o loop contínuo do Atlas |
| `POST /v1/admin/atlas/retomar` | `ADMIN_TOKEN` | Retoma o loop contínuo do Atlas |
| `POST /v1/admin/atlas/ocorrencias/{erro_id}/resolver` | `ADMIN_TOKEN` | Marca ocorrência como `resolvido` ou `pendente` |
| `POST /v1/admin/atlas/ocorrencias/{erro_id}/delegar` | `ADMIN_TOKEN` | Promove ocorrência para a fila de delegações do agente N2 |
| `GET /v1/atlas/delegacoes` | Pública | Lista delegações do Atlas para o agente N2 (`?status=pendente`) |
| `POST /v1/admin/atlas/delegacoes` | `ADMIN_TOKEN` | Cria delegação manualmente na fila N2 |
| `POST /v1/admin/atlas/delegacoes/{delegacao_id}` | `ADMIN_TOKEN` | Atualiza status (`em_andamento` / `concluida` / `rejeitada`) e `resolucao` |

## Delegação Atlas → Agente N2 (ciclo diário)
- O Atlas (LLM local `P0`) monitora 24/7 e, quando detecta erro estrutural ou melhoria de prioridade alta que exige edição no código/specs, cria automaticamente um item na tabela **`atlas_delegacoes`** (ligada por FK a `apps(name)` e `atlas_ocorrencias(erro_id)`).
- O **Agente N2** (Antigravity em rotina diária 1x/dia) lê `GET /v1/atlas/delegacoes?status=pendente`, prioriza `critica → alta → media → baixa`, implementa as correções cirúrgicas com testes, valida segurança e marca cada item como `concluida` (o que resolve automaticamente a ocorrência correspondente no painel do Atlas).

## Variáveis de ambiente
| Variável | Padrão | Efeito |
|---|---|---|
| `GATEWAY_ATLAS` | `1` | `0` desliga o worker automático (usado nos testes) |
| `ATLAS_MODEL` | `qwen2.5-coder:14b` | Modelo local preferido (fallback: `phi4:14b`, `qwen2.5-coder:7b`) |
| `ATLAS_INTERVALO` | `120` | Intervalo em segundos entre varreduras |
| `ATLAS_MAX_POR_RODADA` | `3` | Máximo de erros enviados à LLM por ciclo |
| `ATLAS_TRAVA_S` | `2700` | Tempo (45 min) para considerar `sdlc_agora` travado sem tarefa na fila |
| `ATLAS_COMENTAR_JIRA` | `1` | `0` desativa comentários automáticos no Jira |

## Arquivos
- Código: `gateway/atlas.py`, `gateway/atlas_painel.py`
- Banco: `gateway/db.py` (`atlas_ocorrencias` + FKs)
- UI: `gateway/panel.html` (aba `🏛️ Atlas`)
- Testes: `tests/test_atlas.py`
