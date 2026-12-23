# Talos: medir a memória real de cada processo, parte 2 (Felipe, 23/12/2026)

**Depois de:** `talos-pegada-1-medir.md`

Ligar `gateway/pegada.py` no guardião de memória (`_mem_loop`), que roda a cada 10 s. O `vigiar` já mede só a cada 5 minutos.

## Tarefas

### T1 — ligar no `_mem_loop`
**Arquivos:** gateway/main.py, tests/test_pegada_ligada.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_pegada_ligada.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-pegada-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_pegada_ligada.py']).returncode or (subprocess.run(['git','hash-object','tests/test_pegada_ligada.py'],capture_output=True,text=True).stdout.strip()!='494b0db378018b568aeb361bfe20cac218d4f0a5'))"`
**Nível:** junior
**O QUE:** Fazer a função `_mem_loop` chamar `pegada.vigiar` com o aviso do WhatsApp, sem deixar erro parar o guardião.
**ASSINATURA:** `_mem_loop()`, como hoje.
**EXEMPLOS:**
- uma volta do guardião → `pegada.vigiar(time.time(), whatsapp.notify_admin)`
- `vigiar` levanta erro → `log.exception("medida de memória real falhou")` e o guardião segue
**CASOS-LIMITE:** nenhum além dos exemplos.
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/main.py ===
<<<<
                log.exception("vigia do Talos falhou")
====
                log.exception("vigia do Talos falhou")
            try:
                from . import pegada
                pegada.vigiar(time.time(), whatsapp.notify_admin)
            except Exception:  # noqa: BLE001
                log.exception("medida de memória real falhou")
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
