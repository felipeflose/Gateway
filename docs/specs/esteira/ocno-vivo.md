# Ocno na tela do Tártaro

## Causa (24/12/2026)
Caronte é agente do Panteão e também era o vilão da queda de rede no Tártaro. Felipe pediu para resolver.
O agente continua; o vilão passa a ser Ocno.

## Tarefas

### T1 — Ocno na tela do Tártaro
**Arquivos:** gateway/static/olimpo/tartaro_vivo.js, tests/test_ocno_vivo.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/ocno-vivo-teste > tests/test_ocno_vivo.py && .venv/bin/python -m pytest -q tests/test_ocno_vivo.py && test "$(git hash-object tests/test_ocno_vivo.py)" = "9ff517807cd31950446474c2a52bf20bbfe6f741"`
**Nível:** junior
**O QUE:** na tabela `VILOES`, `rede_http` passa a ser Ocno.
**ASSINATURA:** nenhuma função muda de assinatura
**EXEMPLOS:**
- `VILOES.rede_http` → `["Ocno", "queda de rede"]`
**CASOS-LIMITE:** nenhum
**PASSOS:**
responda só com este bloco, sem escrever nada depois do `=== fim ===`.

=== EDITAR gateway/static/olimpo/tartaro_vivo.js ===
<<<<
rede_http: ["Caronte", "queda de rede"]
====
rede_http: ["Ocno", "queda de rede"]
>>>>
=== fim ===

**NÃO FAÇA:** não reescreva o arquivo; não edite o teste.
