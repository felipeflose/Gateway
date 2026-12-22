# Métricas de processo, parte 1: contas comuns (22/12/2026)

Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `ind`, `semana`, `por_dia`, `taxa` e `comuns`
**Arquivos:** gateway/processo_comuns.py (novo), tests/test_processo_comuns.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo_comuns.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-1-comuns-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo_comuns.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo_comuns.py'],capture_output=True,text=True).stdout.strip()!='0568e7d50a1a93dafc35aa1b50b82f2a7a099d52'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que recebe as linhas de um processo e devolve 5 indicadores com cor.
**ASSINATURA:** `ind(id, nome, valor, unidade, minimo=None, maximo=None)` → dict; `semana(linhas, agora, atras=0)` → lista; `por_dia(linhas, agora)` → lista de 15 números; `taxa(linhas)` → número ou `None`; `comuns(linhas, agora, menos_e_bom=False)` → lista de 5 dicts
Cada linha é `{"inicio": segundos, "fim": segundos ou None, "situacao": "ok"|"ruim"|"aberto"|"outro", "alvo": texto ou None}`.
**EXEMPLOS:**
- `ind("a", "A", 89.9, "%", 90.0)["cor"]` → `"vermelho"`
- `ind("a", "A", None, "%", 90.0)["cor"]` → `"cinza"`
- `taxa` de 4 `ok`, 1 `ruim` e 1 `outro` → `80.0`
**CASOS-LIMITE:** lista vazia → os 5 indicadores de `comuns` com `valor` `None` e `cor` `"cinza"`; menos de 5 linhas `ok`/`ruim` → `taxa` devolve `None`
**PASSOS:**
1. Crie `gateway/processo_comuns.py` com docstring, `from statistics import mean, pstdev`, `D = 86400.0` e `MIN = 5`.
2. `ind`: devolva sempre um dict com as chaves `id`, `nome`, `valor`, `unidade`, `minimo`, `maximo`, `cor`. Se `valor is None`, `valor` é `None` e `cor` é `"cinza"`. Senão `valor = round(float(valor), 2)` e `cor` é `"vermelho"` se (`minimo is not None and valor < minimo`) ou (`maximo is not None and valor > maximo`); senão `"verde"`.
3. `semana`: devolva `[x for x in linhas if atras * 7 * D <= agora - x["inicio"] < (atras + 1) * 7 * D]`.
4. `por_dia`: `dias = [0] * 15`; para cada linha, `i = int((agora - x["inicio"]) // D)`; se `0 <= i < 15`, some 1 em `dias[i]`; devolva `dias`.
5. `taxa`: `fim` = linhas com `situacao` `"ok"` ou `"ruim"`; se `len(fim) < MIN`, `return None`; devolva `100.0 *` quantas são `"ok"` `/ len(fim)`.
6. `comuns`: `dias = por_dia(linhas, agora)`; `media = mean(dias[1:])`; `ritmo = desvio = None`. Se `media >= 1`: `ritmo = dias[0] / media`; `sobra = dias[0] - media`; `desvio = (max(sobra, 0.0) if menos_e_bom else abs(sobra)) / max(pstdev(dias[1:]), 1.0)`.
7. Em `comuns`: `atual = taxa(semana(linhas, agora))`; `passada = taxa(semana(linhas, agora, 1))`; `tendencia` é `None` se uma das duas for `None`, senão `atual - passada`.
8. Em `comuns`: `alvos` = lista de `x["alvo"]` das linhas de `semana(linhas, agora)` que têm alvo; `repeticao = 100.0 * (len(alvos) - len(set(alvos))) / len(alvos)` se `len(alvos) >= MIN`, senão `None`.
9. Devolva, nesta ordem: `ind("ritmo", "Ritmo do dia contra a média de 14 dias", ritmo, "x", None if menos_e_bom else 0.3, 3.0)`, `ind("controle", "Desvio do limite de controle", desvio, "sigma", None, 3.0)`, `ind("acerto", "Acerto em 7 dias", atual, "%", 90.0)`, `ind("tendencia", "Variação do acerto na semana", tendencia, "pontos", -5.0)`, `ind("repeticao", "Volta do mesmo alvo em 7 dias", repeticao, "%", None, 30.0)`.
**NÃO FAÇA:** não use `while`; não leia o banco; não crie outra função; não escreva o arquivo de teste.
