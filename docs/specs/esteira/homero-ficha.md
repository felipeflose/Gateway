# Homero 1: o molde da ficha e a liberação na fila

## Causa
Felipe, 25/12/2026: as fichas dos personagens precisam de muito mais detalhe (base para contar histórias), personagem novo
aparece sempre, e quem escreve é uma LLM: ele escolheu o Claude pela fila.

## Tarefas

### T1 — molde da ficha
**Arquivos:** gateway/homero_ficha.py (novo), tests/test_homero_ficha.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/homero_ficha.py && git cat-file -p refs/sdlc/homero-ficha-teste > tests/test_homero_ficha.py && /Users/felipeflose/Gateway/.venv/bin/python -m pytest -q tests/test_homero_ficha.py && test "$(git hash-object tests/test_homero_ficha.py)" = 44b1a63f107b6b7db9625bfc6675fccddd59ca14`
**Nível:** junior
**O QUE:** funções puras que montam o pedido da ficha e conferem as seções da resposta
**ASSINATURA:** `SECOES` (lista) · `montar_prompt(nome, fatos)` → str · `faltando(texto)` → lista
**EXEMPLOS:**
- `SECOES` → `["O mito", "Aparência", "Personalidade e voz", "Aqui no Gateway", "Relações", "Conflitos e fraquezas", "Episódios", "Ganchos para histórias"]`
- `faltando("## O mito\ntexto")` → `SECOES[1:]`
**CASOS-LIMITE:** `faltando("")` → cópia de `SECOES`
**PASSOS:**
1. `fatos` é um dict com as chaves `mito`, `papel`, `relacoes`, `numeros` (todas str).
2. `montar_prompt` devolve uma string em português com: o `nome`; os quatro fatos, um por linha; o pedido de uma ficha longa
   em Markdown (pelo menos 800 palavras) com um título `## <seção>` para cada item de `SECOES`, na ordem; e as regras
   "Não invente fatos sobre o sistema: use só os fatos e números dados." e "Separe o mito do papel no Gateway."
3. No fim, antes de devolver, troque toda ocorrência de `Felipe` por `o dono` (`.replace`).
4. `faltando`: `[s for s in SECOES if f"## {s}" not in texto]`.
**NÃO FAÇA:** não importe nada do Gateway; nenhum outro arquivo.

### T2 — homero pode pedir o Claude na fila
**Arquivos:** gateway/claude_fila.py, tests/test_zeus_haiku_liberado.py (vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/homero-quem-teste > tests/test_zeus_haiku_liberado.py && /Users/felipeflose/Gateway/.venv/bin/python -m pytest -q tests/test_zeus_haiku_liberado.py tests/test_ariadne.py && grep -q '"angelia", "homero")' gateway/claude_fila.py`
**Nível:** junior
**O QUE:** acrescentar `"homero"` na tupla `QUEM`
**ASSINATURA:** `QUEM = ("odisseu", "zeus", "angelia", "homero")`
**EXEMPLOS:**
- `"homero" in claude_fila.QUEM` → `True`
**CASOS-LIMITE:** nenhum
**PASSOS:**
1. Troque só esta linha:
=== EDITAR ===
<<<<
QUEM = ("odisseu", "zeus", "angelia")         # quem a fila deixa pedir
====
QUEM = ("odisseu", "zeus", "angelia", "homero")   # quem a fila deixa pedir
>>>>
=== fim ===
**NÃO FAÇA:** não mexa em mais nada do arquivo.
