# Felipe libera no grupo (24/12/2026)

Felipe (24/12/2026): o Zeus autoriza tudo e aciona o Felipe o mínimo possível. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Felipe libera no grupo
**Arquivos:** gateway/zeus_libera.py (novo), tests/test_zeus_libera.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/zeus_libera.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_libera.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-ordem-4-libera-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_libera.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_libera.py'],capture_output=True,text=True).stdout.strip()!='e72031afb8dd7255d33a6660380477799d4df264'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que entende "Zeus libera <agente>" e "Zeus nega <agente>" e guarda a liberação por 1 hora.
**ASSINATURA:** `ouvir(texto, agora=None)` → texto de resposta ou `None`; `liberado(agente, agora=None)` → `True` ou `False`
**EXEMPLOS:**
- `ouvir("Zeus libera Argos", agora=1000.0)` → `"⚡ Zeus: argos liberado por 1 hora."`
- `ouvir("Zeus nega argos")` → `"⚡ Zeus: argos segue negado."` e tira a liberação
**CASOS-LIMITE:** `None`, vazio ou conversa comum → `None`
**PASSOS:**
1. Docstring, `import re`, `import time`, `from . import db`.
2. Copie, iguais:
```
KV = "zeus_liberados"
VALE_S = 3600.0
ORDEM = re.compile(r"^\s*zeus\b[,:]?\s+(libera|nega)\s+([\w-]+)\s*[.!]*\s*$", re.I)
```
3. `ouvir`: `m = ORDEM.match(texto or "")`; sem `m` → `None`. `agora = time.time() if agora is None else agora`. Verbo e agente em minúsculas.
4. `dados = db.kv_get(KV) or {}`; `libera` → `dados[agente] = agora + VALE_S`; `nega` → `dados.pop(agente, None)`; `db.kv_set(KV, dados)`; devolva a frase.
5. `liberado`: mesmo `agora`; `return agora < (db.kv_get(KV) or {}).get(agente, 0)`.
**NÃO FAÇA:** não mande mensagem; não use `while`.
