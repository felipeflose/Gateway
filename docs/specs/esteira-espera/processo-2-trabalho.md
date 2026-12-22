# Métricas de processo, parte 2: trabalho com começo e fim (22/12/2026)

**Espera:** só vai para a caixa depois que `processo-1-comuns.md` for aplicada.
Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `trabalho()`
**Arquivos:** gateway/processo_trabalho.py (novo), tests/test_processo_trabalho.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo_trabalho.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-2-trabalho-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo_trabalho.py','tests/test_processo_comuns.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo_trabalho.py'],capture_output=True,text=True).stdout.strip()!='6fe2b37d51270cd6ddd0ce80d79e90bf75d9cf55'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que mede vazão, fila parada, idade e tempo de um processo com começo e fim.
**ASSINATURA:** `trabalho(linhas, agora, limite_h=24.0)` → lista de 5 dicts feitos por `ind`
Cada linha é `{"inicio": segundos, "fim": segundos ou None, "situacao": "ok"|"ruim"|"aberto"|"outro", "alvo": texto ou None}`.
**EXEMPLOS:**
- 7 itens abertos há 100 h → `vazao` 0.0, `estoque` 7.0, `idade` 100.0
- 5 itens de 1, 2, 3, 4 e 5 horas → `mediana` 3.0 e `p95` 5.0
**CASOS-LIMITE:** lista vazia → os 5 com `cor` `"cinza"`; `fim` antes do `inicio` → fora do tempo
**PASSOS:**
1. Crie `gateway/processo_trabalho.py` com docstring, `from math import ceil`, `from statistics import median`, `from .processo_comuns import MIN, ind, semana` e `H = 3600.0`.
2. `s7 = semana(linhas, agora)`; `abertos` = itens de `linhas` com `situacao` `"aberto"`; `fechados` = itens de `s7` com `situacao` diferente de `"aberto"`.
3. `vazao = 100.0 * len(fechados) / len(s7)` se `len(s7) >= MIN`, senão `None`.
4. `estoque = len(abertos) / (len(s7) / 7.0)` se `s7`, senão `None`.
5. `idade = max([(agora - x["inicio"]) / H for x in abertos], default=0.0)` se `linhas`, senão `None`.
6. `tempos` = `sorted` de `(x["fim"] - x["inicio"]) / H` dos `fechados` com `x["fim"]` e `x["fim"] >= x["inicio"]`.
7. `meio = p95 = None`; se `len(tempos) >= MIN`: `meio = median(tempos)` e `p95 = tempos[ceil(0.95 * len(tempos)) - 1]`.
8. Devolva, nesta ordem: `ind("vazao", "Saída sobre entrada em 7 dias", vazao, "%", 90.0)`, `ind("estoque", "Dias de trabalho parado na fila", estoque, "dias", None, 2.0)`, `ind("idade", "Idade do item mais velho em aberto", idade, "h", None, 4 * limite_h)`, `ind("mediana", "Tempo de ponta a ponta (mediana)", meio, "h", None, limite_h)`, `ind("p95", "Tempo de ponta a ponta (95%)", p95, "h", None, 4 * limite_h)`.
**NÃO FAÇA:** não mexa em `gateway/processo_comuns.py`; não use `while`; não leia o banco; não crie outra função; não escreva o arquivo de teste.
