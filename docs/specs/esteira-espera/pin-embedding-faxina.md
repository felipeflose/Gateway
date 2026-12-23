# Faxina forçada não apaga embedding com pin (23/12/2026)

**Depois de:** `apagar-modelo-ausente.md`

Medido em 23/12/2026: o `nomic-embed-text` (Falador) tinha pin e foi apagado duas vezes pela faxina (`forcar=True`
passa por cima de pin). Com pouco SSD o download falha e o Falador fica sem embedding. LLM com pin continua saindo na
faxina; só modelo de embedding com pin passa a ficar.
Peça o MENOR código que passa no Aceite. A resposta nunca é JSON: são blocos `=== EDITAR caminho ===`.

## Tarefas

### T1 — `delete_model` respeita o pin de embedding mesmo com `forcar=True`
**Arquivos:** gateway/ai_queue.py, tests/test_pin_embedding.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_pin_embedding.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/pin-embedding-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_pin_embedding.py','tests/test_ai_queue.py','tests/test_tartaro_model_deleted.py']).returncode or (subprocess.run(['git','hash-object','tests/test_pin_embedding.py'],capture_output=True,text=True).stdout.strip()!='56963370031ddf2c9945ccf96b2e11d7531de97e'))"`
**Nível:** junior
**O QUE:** Uma troca exata na função `delete_model` de `gateway/ai_queue.py` (arquivo grande: só EDITAR).
**ASSINATURA:** nenhuma função nova.
**EXEMPLOS:**
- `nomic-embed-text:latest` com pin, `forcar=True` → `(False, "pin de ...")`, nada é apagado
- `qwen2.5:7b` com pin, `forcar=True` → apaga, como hoje
**CASOS-LIMITE:** embedding sem pin continua sendo apagado.
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/ai_queue.py ===
<<<<
            if prot and not why.startswith("pin de"):
                audit.record("ai", "model_delete_denied", app=app, target=model, status="denied", error=why)
====
            if prot and (not why.startswith("pin de") or "embed" in model):
                audit.record("ai", "model_delete_denied", app=app, target=model, status="denied", error=why)
>>>>
=== fim ===
```
**NÃO FAÇA:** não mude `is_protected`, `_after` nem os testes que já existem.
