# Cérbero: liberar modelo grande só quando a fila também liberaria (Felipe, 23/12/2026)

A fila segura modelo grande (mais de `GRANDE_GB`) quando o swap previsto passa da porta (`_cabe_apertado`). O `destravar_fila`
do Cérbero tira o bloqueio olhando só a memória livre. Regra única: o Cérbero usa a mesma porta da fila.

## Tarefas

### T1 — porta do swap no `destravar_fila`
**Arquivos:** gateway/cerbero.py, tests/test_cerbero_swap.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_cerbero_swap.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/cerbero-porta-swap-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_cerbero_swap.py','tests/test_cerbero.py']).returncode or (subprocess.run(['git','hash-object','tests/test_cerbero_swap.py'],capture_output=True,text=True).stdout.strip()!='e5651eabe1df2bf6d7816d75d44f1a1107757d46'))"`
**Nível:** junior
**O QUE:** Na função `destravar_fila`, só tirar o `waiting_memory` de modelo grande que passa em `q._cabe_apertado`.
**ASSINATURA:** `destravar_fila()` → `list[dict]`, como hoje.
**EXEMPLOS:**
- `precisa_gb` 10, swap 12 GB, 9 GB livres → a tarefa continua `waiting_memory`
- `precisa_gb` 2 ou ausente, swap 12 GB, 9 GB livres → destrava, como hoje
**CASOS-LIMITE:** nenhum além dos exemplos.
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/cerbero.py ===
<<<<
        for t in q._heap:
            if getattr(t, "blocked_reason", None) == "waiting_memory" and ram_ok:
====
        for t in q._heap:
            precisa = float(t.meta.get("precisa_gb") or 0)
            passa = precisa <= q.GRANDE_GB or q._cabe_apertado(mem, precisa, q._esperou_memoria(t))
            if getattr(t, "blocked_reason", None) == "waiting_memory" and ram_ok and passa:
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra função; não mude `gateway/ai_queue.py`; não escreva o arquivo de teste.
