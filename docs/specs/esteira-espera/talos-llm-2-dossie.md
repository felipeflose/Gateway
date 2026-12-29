# Talos: o dossiê entrega chamadas e erros (29/12/2026)

**Depois de:** `talos-llm-1-serie-grafico.md`

Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Ligar a série no dossiê
**Arquivos:** gateway/talos.py, tests/test_talos_llm_dossie.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_llm_dossie.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-llm-dossie-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_llm_dossie.py','tests/test_talos_grafico_cards.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_llm_dossie.py'],capture_output=True,text=True).stdout.strip()!='9f1fdd84213302157005c80ea93812a8408a40b0'))"`
**Nível:** junior
**O QUE:** A função `dossie` passa a devolver `llm_24h`, de `talos_llm.llm_24h`.
**ASSINATURA:** `dossie(agora)` não muda.
**EXEMPLOS:**
- `dossie(agora)["llm_24h"]` → lista de 24 horas
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Troque este trecho exato:
```
    from . import talos_calor
    return {"agora": agora,
```
por este:
```
    from . import talos_calor, talos_llm
    return {"agora": agora,
```
2. Troque este trecho exato:
```
"cards_24h": cards_24h(agora),
```
por este:
```
"cards_24h": cards_24h(agora), "llm_24h": talos_llm.llm_24h(agora),
```
**NÃO FAÇA:** não mude `cards_24h` nem outra chave do dossiê.
