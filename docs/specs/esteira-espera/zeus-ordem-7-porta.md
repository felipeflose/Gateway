# Porta do Zeus para as apps (24/12/2026)

**Depois de:** `zeus-ordem-5-ligar.md`

Felipe (24/12/2026): o Zeus autoriza tudo e aciona o Felipe o mínimo possível. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Porta do Zeus para as apps
**Arquivos:** gateway/zeus_porta.py (novo), tests/test_zeus_porta.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/zeus_porta.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_porta.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-ordem-7-porta-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_porta.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_porta.py'],capture_output=True,text=True).stdout.strip()!='698720c7811ccad0cddb181ad838b4ec82c17894'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que pergunta ao Zeus antes de uma app usar a fila; o "sim" vale 1 hora.
**ASSINATURA:** `passa(app, categoria, acao, agora=None)` → nada, ou levanta `ai_queue.QueueDenied`
**EXEMPLOS:**
- `passa("falador", "videos", "escrever")` pergunta `"usar a fila de IA: videos/escrever"`
- `passa("falador", None, None)` pergunta `"usar a fila de IA: falador/geral"`
**CASOS-LIMITE:** negado → `QueueDenied(f"Zeus: {porque}")` e nada fica guardado
**PASSOS:**
1. Docstring, `import time`, `from . import ai_queue, zeus_ordem`, `VALE_S = 3600.0`, `_cache = {}`.
2. `agora = time.time() if agora is None else agora`; `pergunta = f"usar a fila de IA: {categoria or app}/{acao or 'geral'}"`.
3. Se `_cache.get((app, pergunta), 0) > agora`, `return`.
4. `r = zeus_ordem.perguntar(app, pergunta)`; negado levanta o erro; aprovado → `_cache[(app, pergunta)] = agora + VALE_S`.
**NÃO FAÇA:** não mexa em `ai_queue.py`; não guarde o "não".
