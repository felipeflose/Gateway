# Ocno nas fichas do palco

## Causa (24/12/2026)
Caronte é agente do Panteão e também era o vilão da queda de rede no Tártaro. Felipe pediu para resolver.
O agente continua; o vilão passa a ser Ocno.

## Tarefas

### T1 — Ocno nas fichas do palco
**Arquivos:** painel-anim/src/mito/tartaro/dados.ts, tests/test_ocno_dados.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/ocno-dados-teste > tests/test_ocno_dados.py && .venv/bin/python -m pytest -q tests/test_ocno_dados.py && test "$(git hash-object tests/test_ocno_dados.py)" = "feba12eb0b8494deda0094e3b3ce10efad7394a2"`
**Nível:** junior
**O QUE:** a ficha `rede_http` de `MORADORES` passa a ser de Ocno.
**ASSINATURA:** nenhuma função muda de assinatura
**EXEMPLOS:**
- `MORADORES.rede_http.nome` → `"Ocno"`
**CASOS-LIMITE:** nenhum
**PASSOS:**
responda só com este bloco, sem escrever nada depois do `=== fim ===`.

=== EDITAR painel-anim/src/mito/tartaro/dados.ts ===
<<<<
  rede_http: { nome: "Caronte", erro: "queda de rede", pena: "O barco de Caronte parou no meio do rio, e a mensagem não atravessou.", grave: 1 },
====
  rede_http: { nome: "Ocno", erro: "queda de rede", pena: "Ocno trança a corda, o burro come a outra ponta e a ligação nunca chega ao fim.", grave: 1 },
>>>>
=== fim ===

**NÃO FAÇA:** não mexa em outra ficha; não edite o teste.
