# Zeus responde pela skill (24/12/2026)

Felipe (24/12/2026): o Zeus autoriza tudo e aciona o Felipe o mínimo possível. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Zeus responde pela skill
**Arquivos:** gateway/zeus_respostas.py (novo), tests/test_zeus_respostas.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/zeus_respostas.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_zeus_respostas.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/zeus-ordem-3-respostas-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_zeus_respostas.py']).returncode or (subprocess.run(['git','hash-object','tests/test_zeus_respostas.py'],capture_output=True,text=True).stdout.strip()!='74e6a76d20402abe6a64a9c45532d6684051dada'))"`
**Nível:** pleno
**O QUE:** Arquivo novo que acha a resposta pronta na skill `zeus-respostas`, sem gastar IA.
**ASSINATURA:** `consultar(quem, pergunta)` → `{"aprova", "porque", "quem": "respostas"}` ou `None`
**EXEMPLOS:**
- linha `- falador | usar a fila de IA: * => SIM | use a fila | código` e `consultar("falador", "usar a fila de IA: videos/x")` → `{"aprova": True, "porque": "use a fila", "quem": "respostas"}`
- resposta `FELIPE` com ordem `pede o Felipe` → `{"aprova": False, "porque": "NAO SEI: só o Felipe decide (pede o Felipe)", "quem": "respostas"}`
**CASOS-LIMITE:** variável `ZEUS_RESPOSTAS` vazia, arquivo que não abre ou nenhuma linha que case → `None`; linha fora do formato é ignorada
**PASSOS:**
1. Docstring, `import os`, `import re`, `from fnmatch import fnmatchcase`, `from pathlib import Path`.
2. Copie, iguais:
```
LINHA = re.compile(r"^- ([^|]+?) \| (.+?) => (SIM|NÃO|FELIPE) \| (.+?) \|[^|]*$")
PADRAO = "~/.claude/skills/zeus-respostas/SKILL.md"
```
3. `caminho = os.environ.get("ZEUS_RESPOSTAS", PADRAO)`; vazio → `return None`. Leia com `Path(caminho).expanduser().read_text(encoding="utf-8").splitlines()`; `except OSError` → `None`.
4. Para cada linha (`for`): `m = LINHA.match(linha.strip())`. Vale a PRIMEIRA em que `m and fnmatchcase(quem.lower(), m[1].lower()) and fnmatchcase(pergunta.lower(), m[2].lower())`.
5. `porque` é `m[4]`, ou `f"NAO SEI: só o Felipe decide ({m[4]})"` se `m[3] == "FELIPE"`. `aprova` é `m[3] == "SIM"`. Depois do laço, `return None`.
**NÃO FAÇA:** não escreva no arquivo da skill; não crie outra função.
