# Ocno no painel do Hércules

## Causa (24/12/2026)
Caronte é agente do Panteão e também era o vilão da queda de rede no Tártaro. Felipe pediu para resolver.
O agente continua; o vilão passa a ser Ocno.

## Tarefas

### T1 — Ocno no painel do Hércules
**Arquivos:** gateway/static/hercules_painel.js, tests/test_ocno_hercules.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/ocno-hercules-teste > tests/test_ocno_hercules.py && .venv/bin/python -m pytest -q tests/test_ocno_hercules.py && test "$(git hash-object tests/test_ocno_hercules.py)" = "43262496e45d40771106396e2f317e6426e39336"`
**Nível:** junior
**O QUE:** na tabela `MONSTRO`, `rede_http` passa a ser Ocno.
**ASSINATURA:** nenhuma função muda de assinatura
**EXEMPLOS:**
- `MONSTRO.rede_http` → `"Ocno"`
**CASOS-LIMITE:** nenhum
**PASSOS:**
responda só com este bloco, sem escrever nada depois do `=== fim ===`.

=== EDITAR gateway/static/hercules_painel.js ===
<<<<
rede_http: "Caronte"
====
rede_http: "Ocno"
>>>>
=== fim ===

**NÃO FAÇA:** não reescreva o arquivo; não edite o teste.
