# Boneco do Ocno na tela do Tártaro

## Causa (24/12/2026)
Caronte é agente do Panteão e também era o vilão da queda de rede no Tártaro. Felipe pediu para resolver.
O agente continua; o vilão passa a ser Ocno.

## Tarefas

### T1 — Boneco do Ocno na tela do Tártaro
**Arquivos:** gateway/static/olimpo/tartaro_elenco.js, tests/test_ocno_elenco.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/ocno-elenco-teste > tests/test_ocno_elenco.py && .venv/bin/python -m pytest -q tests/test_ocno_elenco.py && test "$(git hash-object tests/test_ocno_elenco.py)" = "1e8410be14bec8ac977e2a3e6e8bbfeff4324629"`
**Nível:** junior
**O QUE:** o boneco `rede_http` vira um velho barbudo segurando uma corda.
**ASSINATURA:** nenhuma função muda de assinatura
**EXEMPLOS:**
- a ficha usa `arma: "chicote"` (desenha a corda na mão)
**CASOS-LIMITE:** nenhum
**PASSOS:**
responda só com este bloco, sem escrever nada depois do `=== fim ===`.

=== EDITAR gateway/static/olimpo/tartaro_elenco.js ===
<<<<
    rede_http: { pele: "#b9b39c", pano: "#26303a", cabelo: "#26303a", g: 0.86, capuz: 1, caveira: 1, saia: 0.39, tunica: 1, arma: "remo" },
====
    rede_http: { pele: "#b9906c", pano: "#7a6a3a", cabelo: "#b8b0a0", g: 0.86, barba: 0.14, saia: 0.33, tunica: 1, arma: "chicote" },
>>>>
=== fim ===

**NÃO FAÇA:** não apague a arma `remo` nem mexa em outra ficha; não edite o teste.
