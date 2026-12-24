# Cérbero pergunta ao Zeus antes de matar tarefa lenta, parte 1 (Felipe, 23/12/2026)

Regra do dono: um processo não pode demorar muito. Modelo que passa de 15 minutos (rodando, ou esperando memória), o Cérbero
pergunta ao Zeus; se o Zeus deixar, mata. Esta parte cria o arquivo novo; ligar na ronda é a parte 2.

## Tarefas

### T1 — `zeus_matar`
**Arquivos:** gateway/zeus_matar.py (novo), tests/test_zeus_matar.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_matar.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-matar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_matar.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_matar.py'],capture_output=True,text=True).stdout.strip()!='f9d73613cd0bb5fc707e78c9ea3ec4b819048d57'))"`
**Nível:** junior
**O QUE:** Decidir se a tarefa lenta pode morrer e cancelar as que o Zeus deixar.
**ASSINATURA:** `pode_matar(rodando_s, esperando_s, chars)` → `(bool, str)`; `julgar(q, agora)` → `list[dict]`.
**EXEMPLOS:**
- `pode_matar(1200, 0, 0)` → `(True, "demorou 20 min")`
- `pode_matar(1000, 0, 50)` → `(False, "está escrevendo")`
- `pode_matar(899, 0, 0)` → `(False, "dentro do prazo")`
**CASOS-LIMITE:** transcrição (`t.kind == "transcribe"`) e modelo `claude/` ou `nvidia/` não entram; tarefa só esperando a vez (sem `mem_wait_start`) não morre; `q.cancel` devolvendo `False` não conta.
**PASSOS:**
1. `PRAZO_S, TETO_S = 900, 1800`.
2. `pode_matar`: `pior = max(rodando_s, esperando_s)`; se `pior < PRAZO_S`, `return False, "dentro do prazo"`; se `chars > 0 and rodando_s < TETO_S`, `return False, "está escrevendo"`; senão `return True, f"demorou {int(pior // 60)} min"`.
3. `_registrar(t, motivo)`: `from . import cerbero` dentro da função e `return cerbero._registrar_acao(tipo="tarefa_lenta", alvo=t.task_id, severidade="alta", detalhe=f"app={t.app} model={t.model}", acao_tomada=f"Zeus deixou e o Cérbero matou: {motivo}", app=t.app, status="autocura")`.
4. `julgar`: dentro de `with q._lock`, `ativa = q._active` e `tarefas = ([ativa] if ativa else []) + list(q._heap)`; `vivo = q.ao_vivo() or {}`; `feitas = []`.
5. Para cada `t` em `tarefas`: a primeira linha do laço é `if t.kind == "transcribe" or t.model.startswith(("claude/", "nvidia/")): continue`; depois `rodando = agora - t.started_at if t is ativa and t.started_at else 0`; `esperando = agora - t.mem_wait_start if t.mem_wait_start else 0`; `chars = vivo.get("chars", 0) if vivo.get("task_id") == t.task_id else 0`.
6. `deixa, motivo = pode_matar(rodando, esperando, chars)`; se `deixa and q.cancel(t.task_id, by_app="cerbero", reason=f"Zeus deixou: {motivo}")`, `feitas.append(_registrar(t, motivo))`. No fim `return feitas`.
**NÃO FAÇA:** não mate processo do sistema; não mude `gateway/cerbero.py` nem `gateway/zeus.py`; não escreva o arquivo de teste.
