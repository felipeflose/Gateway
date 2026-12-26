# Tela dos turnos: os dados (24/12/2026)

**Depois de:** `turnos-1-regra.md`

Felipe (24/12/2026): quer ver os turnos numa página no Olimpo. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Os dados da tela
**Arquivos:** gateway/turnos_painel.py (novo), tests/test_turnos_painel.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/turnos_painel.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_turnos_painel.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/turnos-4-dados-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_turnos_painel.py']).returncode or (subprocess.run(['git','hash-object','tests/test_turnos_painel.py'],capture_output=True,text=True).stdout.strip()!='d57bb31fbb3fe9ba4301f04d9f62727c29c6f301'))"`
**Nível:** pleno
**O QUE:** Arquivo novo com a rota `GET /v1/turnos`, só para o admin, que diz o turno de agora, quando ele vira e a leva.
**ASSINATURA:** `resumo(agora=None)` → dicionário; `router` com `GET /v1/turnos`
**EXEMPLOS:**
- quinta 12:00 → `{"agora": ..., "de_dia": True, "cards_por_janela": 1, "virada": <quinta 18:30>, "leva": leva.atual()}`
- sábado 00:01 → `de_dia` `False`, `cards_por_janela` `None`, `virada` = segunda 06:30
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Docstring, `import time`, `from fastapi import APIRouter, Depends`, `from . import auth, leva, turnos`.
2. `router = APIRouter()`.
3. `resumo`: `agora = time.time() if agora is None else agora`; `dia = turnos.de_dia(agora)`.
4. `virada`: `inicio = agora - agora % 60`; `next(inicio + 60 * i for i in range(1, 6000) if turnos.de_dia(inicio + 60 * i) != dia)`.
5. `cards_por_janela` é `turnos.CARDS_DE_DIA` se `dia`, senão `None`. `leva` é `leva.atual()`.
6. A rota: `@router.get("/v1/turnos")` numa função `def turnos_agora(_: str = Depends(auth.require_admin)):` que devolve `resumo()`.
**NÃO FAÇA:** não mexa em `gateway/main.py`; não use `while`.
