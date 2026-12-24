# Talos: medir a memória real de cada processo, parte 1 (Felipe, 23/12/2026)

Reenvio de 23/12 para o começo da fila (autorizado pelo Felipe): substitui o KAN-3223.

Em 23/12 o `fseventsd` ocupava mais de 10 GB e o Mac engasgava. O Talos mede por RSS, que não conta memória comprimida nem em
swap, e via 36 MB. O `top` do macOS (coluna MEM) conta. Esta parte cria o arquivo novo; ligar no guardião é a parte 2.
Peça o MENOR código que passa no Aceite. Não feche processo nenhum.

## Tarefas

### T1 — `pegada`
**Arquivos:** gateway/pegada.py (novo), tests/test_pegada.py (novo, vem do git; não escreva)
**Aceite:** `/Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_pegada.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/talos-pegada-medir-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_pegada.py']).returncode or (subprocess.run(['git','hash-object','tests/test_pegada.py'],capture_output=True,text=True).stdout.strip()!='fc6d7d8019232b1f948ce8c3af3ae7acf566f85e'))"`
**Nível:** pleno
**O QUE:** Ler a memória real de cada processo pelo `top` e avisar o nome de quem passa de 4 GB.
**ASSINATURA:** `pegadas(texto)` → lista de `(pid, nome, gb)`; `frase(texto, limite_gb=4.0)` → `str` ou `None`; `vigiar(agora, avisar, rodar=None)` → `str` ou `None`.
**EXEMPLOS:**
- `pegadas("1036   8362M+ fseventsd\n85574  2025M  Code Helper (Plu\n")` → `[(1036, "fseventsd", 8.17), (85574, "Code Helper (Plu", 1.98)]`
- `frase("1036 8362M fseventsd\n")` → `"🗿 Talos: fseventsd (PID 1036) está ocupando 8.2 GB de memória, contando o que foi para o swap. Nada foi fechado."`
- `frase("1 9G llama-server\n")` → `None`
**CASOS-LIMITE:** menos de 300 s desde a última medida → `return None` sem rodar; `rodar` levanta erro → `return None`; texto vazio → `None`.
**PASSOS:**
1. `import re` e `import subprocess`.
2. `LINHA = re.compile(r"^\s*(\d+)\s+(\d+(?:\.\d+)?)([BKMG])[+-]?\s+(.+?)\s*$", re.M)`, `EM_GB = {"B": 1 / 2**30, "K": 1 / 2**20, "M": 1 / 2**10, "G": 1}` e `_estado = {"t": 0.0}`.
3. `pegadas`: para cada achado de `LINHA.findall(texto)` monte `(int(pid), nome, round(float(valor) * EM_GB[unidade], 2))`; devolva do maior `gb` para o menor.
4. `frase`: percorra `pegadas(texto)` com `for`; o primeiro com `gb >= limite_gb` cujo nome não casa `re.search(r"ollama|llama-server", nome, re.I)` devolve `f"🗿 Talos: {nome} (PID {pid}) está ocupando {gb:.1f} GB de memória, contando o que foi para o swap. Nada foi fechado."`; senão `None`.
5. `_top()`: `return subprocess.run(["top", "-l", "1", "-o", "mem", "-n", "5", "-stats", "pid,mem,command"], capture_output=True, text=True, timeout=30).stdout`.
6. `vigiar`: se `agora - _estado["t"] < 300` devolva `None`; grave `_estado["t"] = agora`; `texto = (rodar or _top)()` dentro de `try` com `except Exception: return None`; `f = frase(texto)`; se `f`, chame `avisar(f, key="pegada_culpado", min_interval_s=21600)`; devolva `f`.
**NÃO FAÇA:** não mate processo; não importe nada do `gateway`; não mude outro arquivo.
