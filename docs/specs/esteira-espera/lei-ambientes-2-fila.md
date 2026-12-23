# Todo agente recebe a lei dos ambientes, parte 2: na entrada da fila

**Depois de:** `lei-ambientes-1-texto.md`

Todo agente passa por `AIQueue.submit`, em `gateway/ai_queue.py`. É ali que a lei entra. Peça o MENOR código que passa
no Aceite. A resposta nunca é JSON: são blocos `=== EDITAR caminho ===`.

## Tarefas

### T1 — `submit` passa o pedido por `com_lei`
**Arquivos:** gateway/ai_queue.py, tests/test_lei_na_fila.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_lei_na_fila.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/lei-fila-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_lei_na_fila.py']).returncode or (subprocess.run(['git','hash-object','tests/test_lei_na_fila.py'],capture_output=True,text=True).stdout.strip()!='bd11ecfc695235ed703480e71513210ee7e7d25d'))"`
**Nível:** junior
**O QUE:** Uma troca exata na função `submit` de `gateway/ai_queue.py` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma função nova; usa `lei.com_lei(categoria, payload)` de `gateway/lei.py`.
**EXEMPLOS:**
- categoria `"atlas"` → o prompt começa com `LEI DOS AMBIENTES`
- categoria `"sdlc"` → prompt igual
**CASOS-LIMITE:** nenhum além dos exemplos.
**PASSOS:** responda com este bloco, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/ai_queue.py ===
<<<<
            raise QueueDenied("modelo obrigatório")
        if nvidia_api.eh_remoto(model) or claude_fila.eh_claude(model):
====
            raise QueueDenied("modelo obrigatório")
        from . import lei
        payload = lei.com_lei((category or (app.get("manifest") or {}).get("ai", {}).get("category") or app["name"]).lower(), payload)
        if nvidia_api.eh_remoto(model) or claude_fila.eh_claude(model):
>>>>
=== fim ===
```
**NÃO FAÇA:** não mude nenhuma outra linha de `submit`.
