# Zeus chama a Íris pelo Jira (24/12/2026)

Felipe (24/12/2026): o Zeus chama a Íris (Muse) em vez de mandar WhatsApp. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — O recado
**Arquivos:** gateway/iris_recado.py (novo), tests/test_iris_recado.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/iris_recado.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_iris_recado.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/iris-recado-1-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_iris_recado.py']).returncode or (subprocess.run(['git','hash-object','tests/test_iris_recado.py'],capture_output=True,text=True).stdout.strip()!='82c67c00b0be6d3c583d0148c6a5140c0058fffe'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que cria um card de recado para a Íris, no máximo um por agente por hora.
**ASSINATURA:** `chamar(agente, pergunta, jira=None, agora=None)` → chave do card ou `None`
**EXEMPLOS:**
- `chamar("argos", "trocar a porta")` → `jira.criar("KAN-1", "[Íris] Recado do Zeus: argos", descricao, ["muse/chamado", "fora-da-fila"])`
**CASOS-LIMITE:** mesmo agente há menos de 3600 s → devolve a chave guardada, sem criar; qualquer erro do Jira → `None`, sem guardar
**PASSOS:**
1. Docstring, `import time`, `from . import db`.
2. `agora = time.time() if agora is None else agora`; `dados = db.kv_get("iris_recados") or {}`; `dados[agente]` é `[quando, chave]`.
3. Sem `jira`: `from sdlc.sdlc_agente import _jira` dentro do `try` e `jira = _jira()`.
4. A descrição tem a `pergunta`, a frase "O Zeus não autorizou e precisa do Felipe." e "Para liberar, mande no grupo: Zeus libera " + agente.
5. Crie dentro de `try`/`except Exception`; guarde com `db.kv_set` e devolva a chave.
**NÃO FAÇA:** não mande WhatsApp; não use `while`.
