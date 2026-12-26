# Ligar a delegação no perguntar (24/12/2026)

**Depois de:** `zeus-delega-1-regra.md`

Felipe (24/12/2026): o Zeus delega o que não sabe; o Felipe só no fim da linha. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Delegar antes de avisar
**Arquivos:** gateway/zeus_ordem.py, tests/test_zeus_delega_ligado.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/zeus_delega.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_delega_ligado.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-delega-2-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_delega_ligado.py','tests/test_zeus_ordem.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_delega_ligado.py'],capture_output=True,text=True).stdout.strip()!='84fa9363775f504ade1053a5be3e85d571a58e08'))"`
**Nível:** pleno
**O QUE:** Em `perguntar`, quando a resposta for `NAO SEI`, perguntar ao dono antes de avisar o Felipe.
**ASSINATURA:** `perguntar(agente, pergunta)` não muda.
**EXEMPLOS:**
- `zeus_delega.decidir(agente, pergunta)` devolve dicionário → ele é a resposta, sem aviso
**CASOS-LIMITE:** `decidir` devolve `None` → tudo como hoje
**PASSOS:**
1. Troque este trecho exato:
```
    if r["porque"].upper().startswith("NAO SEI"):
        r["aprova"] = False
```
2. por este:
```
    if r["porque"].upper().startswith("NAO SEI"):
        from . import zeus_delega
        r = zeus_delega.decidir(agente, pergunta) or r
    if r["porque"].upper().startswith("NAO SEI"):
        r["aprova"] = False
```
**NÃO FAÇA:** não mude mais nada.
