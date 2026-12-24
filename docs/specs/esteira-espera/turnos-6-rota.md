# Ligar a rota dos turnos (24/12/2026)

**Depois de:** `turnos-4-dados.md`

Felipe (24/12/2026): a página dos turnos no Olimpo. Peça o MENOR código que passa no Aceite.

## Tarefas

### T1 — Incluir a rota
**Arquivos:** gateway/main.py, tests/test_turnos_rota.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/turnos_painel.py && /Users/felipeflose/Gateway/.venv/bin/python -c "import subprocess,sys; open('tests/test_turnos_rota.py','wb').write(subprocess.run(['git','cat-file','-p','refs/sdlc/turnos-6-rota-teste'],capture_output=True,check=True).stdout); sys.exit(subprocess.run([sys.executable,'-m','pytest','-q','tests/test_turnos_rota.py']).returncode or (subprocess.run(['git','hash-object','tests/test_turnos_rota.py'],capture_output=True,text=True).stdout.strip()!='e4e5608640cf3ef84c9eea66b30680c718c8130b'))"`
**Nível:** junior
**O QUE:** Uma linha nova em `gateway/main.py` que inclui o `router` de `turnos_painel`.
**ASSINATURA:** nada muda.
**EXEMPLOS:**
- `GET /v1/turnos` com o token de admin → 200
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Ache a linha que começa com `from .olimpo_painel import router as _olimpo_router`.
2. Acrescente, na linha seguinte: `from .turnos_painel import router as _turnos_router; app.include_router(_turnos_router)`
**NÃO FAÇA:** não mude nenhuma outra linha.
