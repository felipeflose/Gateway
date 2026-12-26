# Zeus delega o que não sabe (24/12/2026)

Felipe (24/12/2026): o Zeus delega o que não sabe ao dono do assunto. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Quem é o dono e o que ele decide
**Arquivos:** gateway/zeus_delega.py (novo), tests/test_zeus_delega.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/zeus_delega.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_delega.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-delega-1-regra-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_delega.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_delega.py'],capture_output=True,text=True).stdout.strip()!='90ed683a09dba12c2dd57f3b12a4ad9faaa3f2b4'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que acha o dono do assunto e pergunta a ele.
**ASSINATURA:** `dono(pergunta)` → nome ou `None`; `decidir(agente, pergunta, pedir=None)` → `{"aprova", "porque", "quem"}` ou `None`
**EXEMPLOS:**
- `dono("posso mexer no card?")` → `"odisseu"`; `dono("apagar o card")` → `None`
- o modelo responde `{"aprova": true, "porque": "pode"}` → `{"aprova": True, "porque": "pode", "quem": "odisseu"}`
**CASOS-LIMITE:** sem dono, dono igual a `agente`, `ok` falso, resposta sem JSON, `aprova` que não é booleano ou `porque` começando com `NAO SEI` → `None`
**PASSOS:**
1. Docstring, `import json`, `import re`.
2. Copie, iguais:
```
SEM_VOLTA = re.compile(r"\b(apag|exclu|delet|remov)\w*", re.I)
DONOS = (("odisseu", r"\bcards?\b"), ("talos", r"\b(mem[oó]ria|swap|calor|temperatura|quente)\b"),
         ("cerbero", r"\b(fila|processos?)\b"), ("prometeu", r"\bmodelos?\b"))
```
3. `dono`: se `SEM_VOLTA.search(pergunta)`, `None`; senão o primeiro nome de `DONOS` cujo padrão casa (`re.search` com `re.I`); senão `None`.
4. `decidir`: `d = dono(pergunta)`; se `not d or d == agente`, `None`.
5. Sem `pedir`, use `from .panteao import pedir_llm as pedir` dentro da função.
6. Prompt: diga que ele é o `d`, dono do assunto, que o Zeus não soube decidir; ponha `agente` e `pergunta[:600]`; peça só o JSON `{"aprova": true ou false, "porque": "..."}` e `NAO SEI:` se não souber.
7. `r = pedir("zeus", prompt, "delegação para " + d)`. Tire o JSON de `r["response"]` com `re.search(r"\{.*\}", texto, re.S)` e `json.loads` dentro de `try`.
**NÃO FAÇA:** não mande mensagem; não use `while`.
