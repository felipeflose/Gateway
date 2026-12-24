# Rio do Jano: rota

## Causa (24/12/2026)
Felipe pediu na aba do Jano um gráfico fluvial: o rio dos épicos, cards, dev, QA e prod, com todos os braços.

**Depois de:** `rio-1-contar.md`

## Tarefas

### T1 — Rio do Jano: rota
**Arquivos:** gateway/controle.py, tests/test_rio_rota.py (novo, vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/rio-rota-teste > tests/test_rio_rota.py && .venv/bin/python -m pytest -q tests/test_rio_rota.py && test "$(git hash-object tests/test_rio_rota.py)" = "8b9dee96a9ffc2fcdd64f331fe0b56376cf75b50"`
**Nível:** junior
**O QUE:** rota `GET /v1/admin/jano/rio` com os números do rio, guardados por 10 min.
**ASSINATURA:** `rio_do_jano(_)` → `dict`; cache no módulo `_rio`.
**EXEMPLOS:**
- duas chamadas seguidas consultam o Jira uma vez só
**CASOS-LIMITE:** nenhum
**PASSOS:**
responda só com este bloco, sem escrever nada depois do `=== fim ===`.

=== EDITAR gateway/controle.py ===
<<<<
@router.get("/v1/admin/jano/ambientes")
====
_rio: dict = {"em": 0.0, "dados": None}


@router.get("/v1/admin/jano/rio")
def rio_do_jano(_: str = Depends(auth.require_admin)):
    """Números do gráfico fluvial do Jano. São milhares de cards no Jira, por isso vale 10 min."""
    if not _rio["dados"] or time.time() - _rio["em"] > 600:
        from . import jano_guardiao, rio, sdlc_agente
        issues = sdlc_agente._jira().buscar_todos("project = KAN", max_total=10000)
        _rio.update(em=time.time(), dados=rio.contar(issues, jano_guardiao.historico()))
    return _rio["dados"]


@router.get("/v1/admin/jano/ambientes")
>>>>
=== fim ===

**NÃO FAÇA:** não mude outra rota.
