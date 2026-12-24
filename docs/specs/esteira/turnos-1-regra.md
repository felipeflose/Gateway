# Turnos do Mac: dia e noite (24/12/2026)

Felipe (24/12/2026): das 18:30 às 06:30, e de sábado até segunda às 06:30, tudo é prioridade; de dia a prioridade é o Investigador, e cada janela leva 1 card. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — A regra dos turnos
**Arquivos:** gateway/turnos.py (novo), tests/test_turnos.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/turnos.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_turnos.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/turnos-1-regra-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_turnos.py']).returncode or (subprocess.run(['git','hash-object','tests/test_turnos.py'],capture_output=True,text=True).stdout.strip()!='16f914e8bbda378ff061ba7521a606da5bc55162'))"`
**Nível:** junior
**O QUE:** Arquivo novo que diz se é dia e qual a prioridade de uma tarefa.
**ASSINATURA:** `de_dia(agora=None)` → `True` ou `False`; `prioridade(app, categoria, prio, agora=None)` → número
**EXEMPLOS:**
- de segunda a sexta, `de_dia` às 06:30 → `True`; às 18:30 → `False`
- sábado e domingo, a qualquer hora → `False`
- de dia: `prioridade("investigador", "investigador", 4)` → `2`; `prioridade("admin", "sdlc", 1)` → `3`
**CASOS-LIMITE:** de noite, devolva `prio` sem mudar
**PASSOS:**
1. Docstring, `import time`.
2. Copie, igual: `CARDS_DE_DIA = 1`
3. `de_dia`: `t = time.localtime(time.time() if agora is None else agora)`; `return t.tm_wday < 5 and 390 <= t.tm_hour * 60 + t.tm_min < 1110`.
4. `prioridade`: se não `de_dia(agora)`, devolva `prio`. Se `categoria == "sdlc"`, devolva `max(prio, 3)`. Se `app == "investigador"` e `prio > 2`, devolva `2`. Senão `prio`.
**NÃO FAÇA:** não importe nada do Gateway; não use `datetime`.
