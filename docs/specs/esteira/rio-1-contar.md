# Rio do Jano: contar

## Causa (24/12/2026)
Felipe pediu na aba do Jano um gráfico fluvial: o rio dos épicos, cards, dev, QA e prod, com todos os braços.

## Tarefas

### T1 — Rio do Jano: contar
**Arquivos:** gateway/rio.py (novo), tests/test_rio.py (novo, vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/rio-teste > tests/test_rio.py && .venv/bin/python -m pytest -q tests/test_rio.py && test "$(git hash-object tests/test_rio.py)" = "6791b6dc797f22beb094d0be0aaceff99c770b38"`
**Nível:** junior
**O QUE:** contar épicos, cards por situação e entregas do Jano.
**ASSINATURA:** `contar(issues, historico)` → `dict` com as chaves `epicos, cards, a_fazer, dev, feitos, qa, prod, recusadas`.
**EXEMPLOS:**
- `contar([], [])` → todas as chaves com `0`
- issue: `{"fields": {"issuetype": {"name": "Epic"}, "status": {"name": "Concluído"}}}`; item do histórico: `{"status": "promovido"}`
**CASOS-LIMITE:** listas vazias → tudo `0`.
**PASSOS:**
1. `epicos` = quantas issues têm `issuetype.name == "Epic"`. `cards` = todas as outras (épico não é card).
2. Só entre os cards, por `status.name`: `a_fazer` = `"Tarefas pendentes"`; `feitos` = `"Concluído"`; `dev` = `cards - a_fazer - feitos`.
3. `qa` = `len(historico)`; `prod` = quantos itens têm `status == "promovido"`; `recusadas` = `qa - prod`.
**NÃO FAÇA:** não chame Jira, banco nem rede; não importe nada.
