# Três ambientes, parte 2: QA e dev não ligam agentes nem WhatsApp (23/12/2026)

**Depois de:** `tres-ambientes-1-regras.md`

QA e dev rodam o mesmo código da prod, mas não podem mandar WhatsApp, mexer em card nem descarregar os modelos
da prod no Ollama. Peça o MENOR código que passa no Aceite. A resposta nunca é JSON: são blocos `=== EDITAR caminho ===`.

## Tarefas

### T1 — `_startup` para antes dos agentes fora da prod
**Arquivos:** gateway/main.py, tests/test_ambiente_startup.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_ambiente_startup.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/ambiente-startup-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_ambiente_startup.py']).returncode or (subprocess.run(['git','hash-object','tests/test_ambiente_startup.py'],capture_output=True,text=True).stdout.strip()!='d7d61678b876840c45620db4d6530816f7dd8811'))"`
**Nível:** junior
**O QUE:** Uma troca exata na função `_startup` de `gateway/main.py` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma função nova; usa `ambiente.efeitos_externos(os.environ)` de `gateway/ambiente.py`.
**EXEMPLOS:**
- `GATEWAY_AMBIENTE=qa` → liga banco e fila e volta, sem WhatsApp e sem agentes
- `GATEWAY_AMBIENTE` ausente → tudo como hoje
**CASOS-LIMITE:** nenhum além dos exemplos.
**PASSOS:** responda com este bloco, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/main.py ===
<<<<
    _q()
    whatsapp.start_delivery_worker()
====
    _q()
    import os
    from . import ambiente
    if not ambiente.efeitos_externos(os.environ):   # QA e dev: sem agentes, sem WhatsApp
        audit.record("core", "gateway_started", direction="admin")
        return
    whatsapp.start_delivery_worker()
>>>>
=== fim ===
```
**NÃO FAÇA:** não mude nenhuma outra linha de `_startup`.
