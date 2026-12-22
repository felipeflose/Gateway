# Métricas de processo, parte 3: sequência de eventos (22/12/2026)

**Espera:** só vai para a caixa depois que `processo-1-comuns.md` for aplicada.
Desenho completo, números medidos e ordem das partes: `docs/METRICAS_PROCESSO.md`.
A esteira trabalha num worktree em `~/.sdlc`; nada é aplicado em produção sem o botão "aplicar".
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON.

## Tarefas

### T1 — `evento()`
**Arquivos:** gateway/processo_evento.py (novo), tests/test_processo_evento.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_processo_evento.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/processo-3-evento-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_processo_evento.py','tests/test_processo_comuns.py']).returncode or (subprocess.run(['git','hash-object','tests/test_processo_evento.py'],capture_output=True,text=True).stdout.strip()!='c965ab2ab62fe28b73bc900f03c6523c7200848c'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que mede falhas seguidas, silêncio e concentração de um processo sem hora de fim.
**ASSINATURA:** `evento(linhas, agora)` → lista de 5 dicts feitos por `ind`
Cada linha é `{"inicio": segundos, "fim": None, "situacao": "ok"|"ruim"|"outro", "alvo": texto ou None}`.
**EXEMPLOS:**
- falhas há 1, 2, 3 e 4 h, acerto há 60 h, falha há 70 h → `sequencia` 4 e `ultimo_ok` 60.0
- só falhas, 2 delas → `sequencia` 2 e `ultimo_ok` com `valor` `None`
**CASOS-LIMITE:** lista vazia → os 5 com `cor` `"cinza"`
**PASSOS:**
1. Crie `gateway/processo_evento.py` com docstring, `from collections import Counter`, `from .processo_comuns import MIN, ind, por_dia, semana` e `H = 3600.0`.
2. `fim` = itens com `situacao` `"ok"` ou `"ruim"`, com `sorted(..., key=lambda x: -x["inicio"])` (o mais novo primeiro).
3. `acertos` = lista de `x["inicio"]` dos itens `"ok"` de `fim`.
4. `sequencia = None`; se `fim`: `sequencia = len([x for x in fim if not acertos or x["inicio"] > acertos[0]])`.
5. `parados = por_dia(linhas, agora)[:7].count(0)` se `linhas`, senão `None`.
6. `s7 = semana(linhas, agora)`; `silencio = peso = None`. Se `len(s7) >= MIN`: `horas = sorted(x["inicio"] for x in s7) + [agora]` e `silencio = max(b - a for a, b in zip(horas, horas[1:])) / H`.
7. `alvos` = lista de `x["alvo"]` de `s7` que têm alvo; se `len(alvos) >= MIN`: `peso = 100.0 * Counter(alvos).most_common(1)[0][1] / len(alvos)`.
8. `ultimo = (agora - acertos[0]) / H` se `acertos`, senão `None`.
9. Devolva, nesta ordem: `ind("sequencia", "Falhas seguidas agora", sequencia, "falhas", None, 3)`, `ind("parados", "Dias sem atividade na semana", parados, "dias", None, 2)`, `ind("silencio", "Maior silêncio em 7 dias", silencio, "h", None, 48.0)`, `ind("concentracao", "Peso do alvo que mais aparece", peso, "%", None, 50.0)`, `ind("ultimo_ok", "Tempo desde o último acerto", ultimo, "h", None, 48.0)`.
**NÃO FAÇA:** não mexa em `gateway/processo_comuns.py`; não use `while`; não leia o banco; não crie outra função; não escreva o arquivo de teste.
