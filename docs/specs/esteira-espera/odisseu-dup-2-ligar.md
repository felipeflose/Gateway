# Ligar a limpeza na rodada do Odisseu (24/12/2026)

**Depois de:** `odisseu-dup-1-regra.md`

Felipe (24/12/2026): card é assunto do Odisseu. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — A rodada limpa os repetidos
**Arquivos:** gateway/odisseu.py, tests/test_odisseu_duplicados_ligado.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/odisseu_duplicados.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_odisseu_duplicados_ligado.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/odisseu-dup-2-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_odisseu_duplicados_ligado.py','tests/test_odisseu.py']).returncode or (subprocess.run(['git','hash-object','tests/test_odisseu_duplicados_ligado.py'],capture_output=True,text=True).stdout.strip()!='5b88dfe7865765fac8311646cf6f7750a7fc12b7'))"`
**Nível:** pleno
**O QUE:** Em `rodar_ciclo`, limpar os repetidos logo depois de buscar os cards.
**ASSINATURA:** `rodar_ciclo` não muda.
**EXEMPLOS:**
- dois cards repetidos no Jira → só o mais novo é auditado
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Troque este trecho exato:
```
        issues = buscar_fn(JQL_ENTRADA) or []
```
2. por este:
```
        issues = buscar_fn(JQL_ENTRADA) or []
        from . import odisseu_duplicados
        issues = odisseu_duplicados.limpar(jira, issues)
```
**NÃO FAÇA:** não mude mais nada.
