# Talos: reiniciar o `fseventsd` inchado, parte 2 (Felipe, 23/12/2026)

**Depois de:** `talos-cura-1-fseventsd.md` e `talos-pegada-2-ligar.md`

Ligar `gateway/talos_cura.py` no guardião de memória (`_mem_loop`).

## Tarefas

### T1 — ligar a cura no `_mem_loop`
**Arquivos:** gateway/main.py, tests/test_talos_cura_ligada.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_cura_ligada.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-cura-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_cura_ligada.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_cura_ligada.py'],capture_output=True,text=True).stdout.strip()!='58eae52ab7ae738aea18a5544233a24105c4b66d'))"`
**Nível:** junior
**O QUE:** Fazer a função `_mem_loop` chamar `talos_cura.curar` com a memória e o aviso do WhatsApp, sem deixar erro parar o guardião.
**ASSINATURA:** `_mem_loop()`, como hoje.
**EXEMPLOS:**
- uma volta do guardião → `talos_cura.curar(time.time(), mem, whatsapp.notify_admin)`
- `curar` levanta erro → `log.exception("cura do Talos falhou")` e o guardião segue
**CASOS-LIMITE:** nenhum além dos exemplos.
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/main.py ===
<<<<
                log.exception("medida de memória real falhou")
====
                log.exception("medida de memória real falhou")
            try:
                from . import talos_cura
                talos_cura.curar(time.time(), mem, whatsapp.notify_admin)
            except Exception:  # noqa: BLE001
                log.exception("cura do Talos falhou")
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
