# Jano, parte 1: juntar o card aprovado no branch qa (Felipe, 23/12/2026)

Jano é o agente que leva a mudança do branch do card para o `qa` e do `qa` para a `main`. Regra fixa, sem IA decidindo.
Esta parte só junta no `qa`. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — `juntar_no_qa`
**Arquivos:** gateway/jano.py (novo), tests/test_jano_juntar.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_jano_juntar.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/jano-juntar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_jano_juntar.py']).returncode or (subprocess.run(['git','hash-object','tests/test_jano_juntar.py'],capture_output=True,text=True).stdout.strip()!='8fc5146e0d905c5ff0ecdf2eeaa6b4e1b9fddc33'))"`
**Nível:** pleno
**O QUE:** Fazer o merge de um ramo na cópia de trabalho que está no branch `qa`, sem nunca deixar sujeira.
**ASSINATURA:** `juntar_no_qa(pasta, ramo)` → `{"status": str, "sha": str}`, onde `sha` é o `HEAD` da pasta ao terminar.
**EXEMPLOS:**
- merge limpo → `"juntou"`
- conflito → `git merge --abort` e `"conflito"`
**CASOS-LIMITE:** nesta ordem: branch atual diferente de `qa` → `"fora_do_qa"`; `git status --porcelain --untracked-files=no` com saída → `"sujo"`; `git rev-parse --verify --quiet <ramo>^{commit}` falha → `"sem_ramo"`.
**PASSOS:**
1. `g(*args)` roda `subprocess.run(["git", *args], cwd=str(pasta), capture_output=True, text=True)`.
2. `r(status)` devolve `{"status": status, "sha": g("rev-parse", "HEAD").stdout.strip()}`.
3. Os casos-limite (o branch atual é `g("branch", "--show-current").stdout.strip()`).
4. `g("merge", "--no-ff", "--no-edit", ramo)`; código diferente de 0 → abort e `"conflito"`; senão `"juntou"`.
**NÃO FAÇA:** não use `checkout`, `switch`, `reset`, `push` nem `clean`.
