# Talos esfria pelo software (24/12/2026)

Felipe (24/12/2026): o controle do calor é pelo agente, não por hardware. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Decidir se a tarefa espera o chip esfriar
**Arquivos:** gateway/talos_resfriar.py (novo), tests/test_talos_resfriar.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/talos_resfriar.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_resfriar.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-calor-4-resfriar-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_resfriar.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_resfriar.py'],capture_output=True,text=True).stdout.strip()!='49aa12590f95518fce5e7df6f4d289dc04f73d1e'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que diz se uma tarefa de fundo deve esperar porque o chip está quente.
**ASSINATURA:** `segurar(prioridade, criada_em, agora=None)` → `True` ou `False`; `zerar()` → esquece o estado
**EXEMPLOS:**
- última leitura 90 °C: `segurar(4, agora-30, agora)` → `True`; `segurar(1, agora-30, agora)` → `False`
- depois de segurar, leitura 78 °C → `True`; leitura 75 °C → `False`
**CASOS-LIMITE:** prioridade `<= 1` → `False`; esperou 600 s ou mais → `False`; sem leitura nos últimos 180 s, ou `temp_c` nulo → `False`
**PASSOS:**
1. Docstring, `import time`, `from . import db`. Não importe `talos`.
2. Copie, iguais:
```
LIGA_C, SOLTA_C = 80.0, 75.0
ESPERA_MAX_S, VALIDADE_S = 600.0, 180.0
_estado = {"quente": False}
```
3. `zerar`: `_estado["quente"] = False`.
4. `segurar`: `agora = time.time() if agora is None else agora`.
5. `lido = db.one("SELECT temp_c FROM memoria_leituras WHERE ts>? ORDER BY ts DESC LIMIT 1", (agora - VALIDADE_S,))`. `db.one` devolve dicionário ou `None`.
6. Sem `lido` ou `lido["temp_c"]` `None`: `_estado["quente"] = False`.
7. Senão: se a temperatura `> LIGA_C`, `quente = True`; se `<= SOLTA_C`, `quente = False`; entre os dois não muda.
8. Devolva `_estado["quente"] and prioridade > 1 and agora - criada_em < ESPERA_MAX_S`.
**NÃO FAÇA:** não grave no banco; não chame comandos do sistema; não cancele tarefa; não use `while`.
