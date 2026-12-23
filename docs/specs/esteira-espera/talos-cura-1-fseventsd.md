# Talos: reiniciar o `fseventsd` inchado, parte 1 (Felipe, 23/12/2026)

**Depois de:** `talos-pegada-1-medir.md`

Em 23/12 o `fseventsd` passou de 10 GB e levou o swap a 12,9 GB. O dono decidiu: o Talos resolve. É o único processo que ele mata
(os apps ele desliga pelo `talos_apps`). O comando só funciona com a regra do sudoers que o dono instala; sem ela, o Talos registra e avisa.
Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — `talos_cura`
**Arquivos:** gateway/talos_cura.py (novo), tests/test_talos_cura.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_talos_cura.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-cura-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_talos_cura.py']).returncode or (subprocess.run(['git','hash-object','tests/test_talos_cura.py'],capture_output=True,text=True).stdout.strip()!='d92c4722a18504e2236710a5e136d966bd456c75'))"`
**Nível:** junior
**O QUE:** Quando o swap passa de 4 GB e o `fseventsd` ocupa 4 GB ou mais, reiniciá-lo, registrar e avisar.
**ASSINATURA:** `curar(agora, mem, avisar, rodar=None)` → `str` ou `None`. `rodar(cmd)` devolve um objeto com `returncode` e `stdout`.
**EXEMPLOS:**
- `fseventsd` com 8362M, swap 12 GB, comando com código 0 → `"fseventsd reiniciado"`
- o mesmo com código 1 → `"sem permissão para reiniciar o fseventsd"`
- swap 3,9 GB → `None` sem rodar nada
**CASOS-LIMITE:** nesta ordem: `mem["swap_gb"] < 4.0` ou menos de 300 s desde a última medida → `return None` sem rodar; `top` levanta erro → `None`; sem `fseventsd` de 4 GB ou mais → `None`; menos de 3600 s desde o último reinício → `None`.
**PASSOS:**
1. `import subprocess` e `from . import pegada, talos`.
2. `COMANDO = ["sudo", "-n", "/usr/bin/killall", "fseventsd"]` e `_estado = {"medida": 0.0, "cura": 0.0}`.
3. `_rodar(cmd)`: `return subprocess.run(cmd, capture_output=True, text=True, timeout=30)`.
4. Primeiro caso-limite; depois `_estado["medida"] = agora` e `rodar = rodar or _rodar`.
5. `texto = rodar(["top", "-l", "1", "-o", "mem", "-n", "5", "-stats", "pid,mem,command"]).stdout` dentro de `try` com `except Exception: return None`.
6. `gb = next((g for _, nome, g in pegada.pegadas(texto) if nome == "fseventsd" and g >= 4.0), None)`.
7. Se `gb is None` ou `agora - _estado["cura"] < 3600`: `return None`. Depois `_estado["cura"] = agora`.
8. `ok = rodar(COMANDO).returncode == 0`; `porque = f"fseventsd com {gb:.1f} GB e swap em {mem['swap_gb']:.1f} GB"`; `resultado = "fseventsd reiniciado" if ok else "sem permissão para reiniciar o fseventsd"`.
9. `talos.registrar("regra", "fseventsd_inchado", "reiniciar_fseventsd" if ok else "nada", porque, resultado, mem, agora)`.
10. `avisar(f"🗿 Talos: {porque}. {resultado}.", key="talos_fseventsd", min_interval_s=3600)` e `return resultado`.
**NÃO FAÇA:** não reinicie nem mate outro processo; não mude o comando; não mude outro arquivo.
