# Homero 3: ligar no Gateway

**Depois de:** `homero-escreve.md`

## Tarefas

### T1 — rotas e worker no main.py
**Arquivos:** gateway/main.py
**Aceite:** `grep -q 'include_router(_homero_router)' gateway/main.py && grep -q 'homero.start_worker()' gateway/main.py && /Users/felipeflose/Gateway/.venv/bin/python -m pytest -q tests/test_homero.py && /Users/felipeflose/Gateway/.venv/bin/python -c "from gateway.main import app; assert any(getattr(r,'path','')=='/v1/homero.md' for r in app.routes)"`
**Nível:** junior
**O QUE:** duas linhas novas no `main.py`
**ASSINATURA:** nenhuma
**EXEMPLOS:**
- `GET /v1/homero` → 200
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Acrescente a rota:
=== EDITAR ===
<<<<
from .tartaro_painel import router as _tartaro_router; app.include_router(_tartaro_router)
====
from .tartaro_painel import router as _tartaro_router; app.include_router(_tartaro_router)
from .homero import router as _homero_router; app.include_router(_homero_router)   # 📜 Homero (fichas)
>>>>
=== fim ===
2. Ligue o worker:
=== EDITAR ===
<<<<
    nemesis.start_worker()          # agente Nêmesis: guardiã da auditoria e conformidade (N2: Dike)
====
    nemesis.start_worker()          # agente Nêmesis: guardiã da auditoria e conformidade (N2: Dike)
    from . import homero; homero.start_worker()   # 📜 Homero: fichas dos personagens
>>>>
=== fim ===
**NÃO FAÇA:** nenhuma outra mudança.
