# Ocno no nome da métrica

## Causa (24/12/2026)
Caronte é agente do Panteão e também era o vilão da queda de rede no Tártaro. Felipe pediu para resolver.
O agente continua; o vilão passa a ser Ocno.

## Tarefas

### T1 — Ocno no nome da métrica
**Arquivos:** gateway/hercules_perf_metricas.py, tests/test_ocno_metrica.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/ocno-metrica-teste > tests/test_ocno_metrica.py && .venv/bin/python -m pytest -q tests/test_ocno_metrica.py && test "$(git hash-object tests/test_ocno_metrica.py)" = "f03a56041460ee60d7d96c90991b6ba3ee246880"`
**Nível:** junior
**O QUE:** a métrica `hp06_cat_rede_http_abertos` cita Ocno.
**ASSINATURA:** nenhuma função muda de assinatura
**EXEMPLOS:**
- rótulo → ``Monstros `rede_http` (Ocno) abertos no Tártaro``
**CASOS-LIMITE:** nenhum
**PASSOS:**
responda só com este bloco, sem escrever nada depois do `=== fim ===`.

=== EDITAR gateway/hercules_perf_metricas.py ===
<<<<
        ("hp06_cat_rede_http_abertos", "rede_http", "Monstros `rede_http` (Caronte) abertos no Tártaro", 100, 600),
====
        ("hp06_cat_rede_http_abertos", "rede_http", "Monstros `rede_http` (Ocno) abertos no Tártaro", 100, 600),
>>>>
=== fim ===

**NÃO FAÇA:** não mude chave nem meta; não edite o teste.
