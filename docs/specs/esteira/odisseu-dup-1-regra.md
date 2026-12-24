# Odisseu tira card repetido (24/12/2026)

Felipe (24/12/2026): card é assunto do Odisseu. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — A regra do card repetido
**Arquivos:** gateway/odisseu_duplicados.py (novo), tests/test_odisseu_duplicados.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/odisseu_duplicados.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_odisseu_duplicados.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/odisseu-dup-1-regra-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_odisseu_duplicados.py']).returncode or (subprocess.run(['git','hash-object','tests/test_odisseu_duplicados.py'],capture_output=True,text=True).stdout.strip()!='00e3e4254cd53e258136e73790fedbb4b0de0275'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que acha cards da mesma tarefa, deixa o mais novo e tira `pronto-para-ia` dos outros.
**ASSINATURA:** `limpar(jira, issues)` → a lista `issues` sem os repetidos, na mesma ordem
**EXEMPLOS:**
- `[gateway] T1 — X` (KAN-3335) e `[mac-mini] T1 — X` (KAN-3339), mesma "Spec completa" → fica KAN-3339
- KAN-3335 recebe `jira.tirar_label("KAN-3335", "pronto-para-ia")` e `jira.comentar("KAN-3335", "Odisseu: repetido de KAN-3339.")`
**CASOS-LIMITE:** sem a linha `Spec completa:`, sem a label `pronto-para-ia` ou com `statusCategory` diferente de `"new"` → não entra em grupo e fica como está
**PASSOS:**
1. Docstring, `import re`, `from sdlc.sdlc import adf_to_text`.
2. Copie, igual: `SPEC = re.compile(r"Spec completa:\s*(\S+\.md)")`
3. Para cada issue: `f = issue["fields"]`; só entra se `"pronto-para-ia" in f.get("labels", [])` e `f["status"]["statusCategory"]["key"] == "new"`.
4. `m = SPEC.search(adf_to_text(f.get("description")))`; sem `m`, não entra.
5. A chave do grupo é `(re.sub(r"^\[[^\]]*\]\s*", "", f["summary"]), m[1])`.
6. Em cada grupo fica o de maior número: `int(issue["key"].split("-")[1])`. Nos outros, chame `tirar_label` e `comentar`.
**NÃO FAÇA:** não apague card; não mude status; não use `while`.
