# Odisseu — Guardião da Qualidade dos Cards no Jira

- **Parceiro N2:** **🦉 Atena** *(Deusa da Sabedoria e Arquitetura)* · **Ver:** [PANTEAO.md](PANTEAO.md)
- **Contexto histórico:** Rei de Ítaca célebre por sua *métis* (astúcia prática) na *Odisseia*, guiado diretamente por **Atena** — quando o enigma de um card é ambíguo demais, Odisseu recorre à sabedoria estratégica de Atena no N2.

> Agente residente no Gateway (`gateway/odisseu.py`) que audita e corrige cards mal escritos ou incompletos no Jira **antes** da esteira SDLC tentar executá-los, usando a fila oficial de IA (`P2`) e delegando para o Agente N2 quando o card exige refinamento humano/arquitetural.

## Posição na arquitetura do Gateway
- **🐺 Cérbero** → Infraestrutura, Fila de IA, Memória 16 GB e Processos Zumbis.
- **🧭 Odisseu** → Entrada (Jira): garante que todo card chegue no padrão SDD da esteira.
- **🏛️ Atlas** → Execução (Esteira SDLC): trata erros pós-execução, perfis de modelos e DORA.
- **Agente N2 (rotina diária 08:00)** → Resolve as delegações dos 3 agentes na fila compartilhada `atlas_delegacoes`.

## Modelo (22/12/2026)
O Odisseu usa o Claude Haiku (`claude/haiku`, `gateway/claude_fila.py`), pela pista expressa da fila e só pela
assinatura. O modelo local do Prometeu assume se o Haiku falhar (10 min de descanso), passar de 600 chamadas em 24 h
(`CLAUDE_FILA_MAX_DIA`) ou a memória estiver crítica. Para desligar: `ODISSEU_MODELO=` (vazio).

## Como o Odisseu trabalha
1. **Auditoria determinística (0–100 pts):** verifica `app` (label ou épico pai `jira_epic`), `Spec`, `Arquivos` reais no repositório (ou `(novo)` em pasta válida), `Aceite` verificável e seguro (bloqueia comandos perigosos) e seções do molde SDD (`O QUE`, `ASSINATURA`, `EXEMPLOS`, `CASOS-LIMITE`, `PASSOS`, `NÃO FAÇA`).
2. **Card já pronto (nota ≥ 80, 0 problemas):** marca `aprovado` sem gastar GPU.
3. **Card incompleto / mal escrito:**
   - Coleta lista real de arquivos do repositório da app para impedir caminhos alucinados.
   - Pede à LLM local pela **fila oficial de IA** (`category="odisseu"`, `priority=2`) para reescrever o card no molde SDD.
   - **Portão pós-LLM:** audita novamente a descrição gerada pela LLM antes de tocar no Jira.
   - Se passar no portão → atualiza a descrição + labels faltantes no Jira e marca `ajustado`.
   - Se a LLM indicar ambiguidade (`conseguiu=false`) ou falhar no portão → **delega ao Agente N2** (`atlas_delegacoes`, `origem='odisseu'`) e comenta no Jira.

## Métricas de controle (`metricas_controle` + Prometheus `odisseu_*`)
- **Prontidão Geral (%)** (`prontidao_geral_pct`)
- **Solução do Odisseu (%)** (`solucao_odisseu_pct`: % dos cards problemáticos corrigidos sozinho)
- **Delegação → N2 (%)** (`delegacao_n2_pct`)
- **% Solução do N2** (`solucao_n2_pct`)

## Endpoints (`gateway/odisseu_painel.py`) & UI
- Aba **🧭 Odisseu** (`http://127.0.0.1:3050/#odisseu`, atualização ao vivo a cada 2s).
- `GET /v1/odisseu`, `GET /v1/admin/odisseu`
- `POST /v1/admin/odisseu/rodar`, `/pausar`, `/retomar`, `/cards/{card_key}/reavaliar`

## Arquivos
- `gateway/odisseu.py`, `gateway/odisseu_painel.py`, `gateway/db.py`, `gateway/panel.html`, `tests/test_odisseu.py`
