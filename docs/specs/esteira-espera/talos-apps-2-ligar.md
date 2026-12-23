# Talos: desligar apps para caber um modelo pesado, parte 2 (Felipe, 23/12/2026)

**Depois de:** `talos-apps-1-desligar.md`

Ligar `gateway/talos_apps.py` no guardião de memória (`_mem_loop`).

## Tarefas

### T1 — ligar os apps no `_mem_loop`
**Arquivos:** gateway/main.py, tests/test_talos_apps_ligado.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_apps_ligado.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-apps-ligar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_apps_ligado.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_apps_ligado.py'],capture_output=True,text=True).stdout.strip()!='15e6a939524d2885600124b626d4e40c6367ead1'))"`
**Nível:** junior
**O QUE:** Fazer a função `_mem_loop` chamar `talos_apps.ajustar` com a fila, a memória e o aviso do WhatsApp.
**ASSINATURA:** `_mem_loop()`, como hoje.
**EXEMPLOS:**
- uma volta do guardião → `talos_apps.ajustar(_q(), time.time(), mem, whatsapp.notify_admin)`
- `ajustar` levanta erro → `log.exception("apps do Talos falharam")` e o guardião segue
**CASOS-LIMITE:** nenhum além dos exemplos.
**PASSOS:** responda com este bloco `=== EDITAR ===`, igual, e nada depois do `=== fim ===`:

```
=== EDITAR gateway/main.py ===
<<<<
                log.exception("vigia do Talos falhou")
====
                log.exception("vigia do Talos falhou")
            try:
                from . import talos_apps
                talos_apps.ajustar(_q(), time.time(), mem, whatsapp.notify_admin)
            except Exception:  # noqa: BLE001
                log.exception("apps do Talos falharam")
>>>>
=== fim ===
```
**NÃO FAÇA:** não mande o arquivo inteiro; não mude outra linha; não escreva o arquivo de teste.
