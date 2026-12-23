# Cérbero pergunta ao Zeus antes de matar tarefa lenta, parte 2 (Felipe, 23/12/2026)

**Depois de:** `zeus-matar-1-regra.md`

Ligar `gateway/zeus_matar.py` na ronda do Cérbero (`rodar_ciclo`).

## Tarefas

### T1 — julgar as lentas na ronda
**Arquivos:** gateway/cerbero.py, tests/test_zeus_matar_ligado.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_matar_ligado.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-matar-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_matar_ligado.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_matar_ligado.py'],capture_output=True,text=True).stdout.strip()!='7fd6c9fd945f435359d146b84361c6fa2955e32e'))"`
**Nível:** junior
**O QUE:** Na função `rodar_ciclo`, somar às ações o que `zeus_matar.julgar` devolver.
**ASSINATURA:** `rodar_ciclo(*, forcar_ram=False)` → `dict`, como hoje.
**EXEMPLOS:**
- uma ronda → `zeus_matar.julgar(ai_queue.get_queue(), time.time())` e as ações entram em `acoes`
**CASOS-LIMITE:** nenhum.
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/cerbero.py ===
<<<<
        acoes += limpar_zumbis_fila()
====
        acoes += limpar_zumbis_fila()
        from . import zeus_matar
        acoes += zeus_matar.julgar(ai_queue.get_queue(), time.time())
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
