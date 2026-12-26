# Zeus chama a Íris pelo Jira (24/12/2026)

Felipe (24/12/2026): o Zeus chama a Íris (Muse) em vez de mandar WhatsApp. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — O recado
**Arquivos:** gateway/iris_recado.py (novo), tests/test_iris_recado.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/iris_recado.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_iris_recado.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/iris-recado-1-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_iris_recado.py']).returncode or (subprocess.run(['git','hash-object','tests/test_iris_recado.py'],capture_output=True,text=True).stdout.strip()!='064eb8dbca2c9c7e8a7d9527573132590a714ca9'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que cria um card de recado para a Íris, no máximo um por agente por hora.
**ASSINATURA:** `chamar(agente, pergunta, jira=None, agora=None)` → chave do card ou `None`
**EXEMPLOS:**
- `chamar("argos", "trocar a porta")` → `jira.criar("KAN-1", "[ÍRIS] Pedido do Zeus: argos", descricao, ["para-iris", "fora-da-fila"])`
**CASOS-LIMITE:** antes das 06:30 ou a partir das 22:00 (a Íris não está olhando) → `None`; mesmo agente há menos de 3600 s → devolve a chave guardada; qualquer erro do Jira → `None`, sem guardar
**PASSOS:**
1. Docstring, `import time`, `from . import db`.
2. `agora = time.time() if agora is None else agora`; `dados = db.kv_get("iris_recados") or {}`; `dados[agente]` é `[quando, chave]`.
3. `h = time.localtime(agora)`; se não `390 <= h.tm_hour * 60 + h.tm_min < 1320`, devolva `None`.
4. Sem `jira`: `from sdlc.sdlc_agente import _jira` dentro do `try` e `jira = _jira()`.
5. A descrição são quatro linhas: `Pedido: decidir se ` + agente + ` pode fazer isto`; `Contexto: ` + pergunta + ` (o Zeus não soube autorizar)`; `Urgência: normal`; `O que você espera de volta: decisão do Felipe. Para liberar, ele manda no grupo: Zeus libera ` + agente.
6. Crie dentro de `try`/`except Exception`; guarde com `db.kv_set` e devolva a chave.
**NÃO FAÇA:** não mande WhatsApp; não use `while`.
