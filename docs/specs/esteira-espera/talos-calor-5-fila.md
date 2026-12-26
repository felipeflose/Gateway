# A fila espera o chip esfriar (24/12/2026)

**Depois de:** `talos-calor-4-resfriar.md`

Felipe (24/12/2026): o controle do calor é pelo agente. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — A fila pergunta ao Talos
**Arquivos:** gateway/ai_queue.py, tests/test_talos_resfriar_fila.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/talos_resfriar.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_resfriar_fila.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-calor-5-fila-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_resfriar_fila.py','tests/test_ai_queue.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_resfriar_fila.py'],capture_output=True,text=True).stdout.strip()!='76e6687010b307c20f2bbd6f5b54ba39050e116f'))"`
**Nível:** pleno
**O QUE:** O método `_segurado` passa a segurar a tarefa quando `talos_resfriar.segurar` mandar.
**ASSINATURA:** `_segurado(self, t)` não muda.
**EXEMPLOS:**
- `talos_resfriar.segurar` devolve `True` → `_segurado(t)` devolve `True`
- tarefa com `category == "sdlc"` → o Talos recebe prioridade `2` (a esteira roda em P1 e é a que mais esquenta)
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Em `_segurado`, troque este trecho exato:
```
        if getattr(t, "blocked_reason", None) == "waiting_memory":
            return True
        if time.time() >= self._grandes_esperam_ate or t.kind == "transcribe":
```
2. por este:
```
        if getattr(t, "blocked_reason", None) == "waiting_memory":
            return True
        from . import talos_resfriar
        if talos_resfriar.segurar(2 if t.category == "sdlc" else t.priority, t.created_at):
            return True
        if time.time() >= self._grandes_esperam_ate or t.kind == "transcribe":
```
**NÃO FAÇA:** não mude outro método; não cancele nem freie a tarefa que está rodando.
