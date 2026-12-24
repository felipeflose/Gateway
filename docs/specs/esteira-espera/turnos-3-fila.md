# A fila segue o turno (24/12/2026)

**Depois de:** `turnos-1-regra.md`

Felipe (24/12/2026): de dia, o Investigador passa na frente. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — A fila segue o turno
**Arquivos:** gateway/ai_queue.py, tests/test_turnos_fila.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/turnos.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_turnos_fila.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/turnos-3-fila-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_turnos_fila.py','tests/test_ai_queue.py']).returncode or (subprocess.run(['git','hash-object','tests/test_turnos_fila.py'],capture_output=True,text=True).stdout.strip()!='d7110d5cab6a8413c8cabd62be737899eb0ab789'))"`
**Nível:** pleno
**O QUE:** Depois de calcular a prioridade da tarefa nova, a fila pergunta o turno.
**ASSINATURA:** nada muda.
**EXEMPLOS:**
- de dia, tarefa do `investigador` entra com prioridade `2`
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Troque este trecho exato:
```
prio = self._priority_for(app, category, priority)
```
2. por estas três linhas, com o mesmo recuo da linha trocada:
```
prio = self._priority_for(app, category, priority)
        from . import turnos
        prio = turnos.prioridade(app["name"], category, prio)
```
**NÃO FAÇA:** não mude `_priority_for`.
