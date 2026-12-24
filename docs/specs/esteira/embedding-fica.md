# O embedding fica no SSD

## Causa (24/12/2026)
O `nomic-embed-text` foi baixado 24 vezes em 24 h. Embedding não faz as provas do Prometeu, então nunca tem 100%
em tudo e sai do disco depois de usado. Felipe aprovou a exceção. A escolha de LLM pequena continua do Prometeu.

## Tarefas

### T1 — Embedding tem motivo para ficar
**Arquivos:** gateway/disco.py, tests/test_disco_embedding.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/embedding-fica-teste > tests/test_disco_embedding.py && .venv/bin/python -m pytest -q tests/test_disco_embedding.py tests/test_disco.py tests/test_hestia_honesta.py && test "$(git hash-object tests/test_disco_embedding.py)" = "b4075a0baa1925423aed88c83358ec65e1e1d3cb"`
**Nível:** junior
**O QUE:** `motivo_para_ficar` segura no disco todo modelo de embedding (nome com `embed`).
**ASSINATURA:** `motivo_para_ficar(model)` → `"embedding não faz prova"` para embedding; o resto não muda
**EXEMPLOS:**
- `motivo_para_ficar("nomic-embed-text:latest")` → `"embedding não faz prova"`
**CASOS-LIMITE:** `phi4:14b` continua devolvendo `None`.
**PASSOS:** responda só com este bloco, sem escrever nada depois do `=== fim ===`.

=== EDITAR gateway/disco.py ===
<<<<
    if model in fazendo_prova():
        return "fazendo prova"
====
    if "embed" in model:
        return "embedding não faz prova"
    if model in fazendo_prova():
        return "fazendo prova"
>>>>
=== fim ===

**NÃO FAÇA:** não mexa em outra função; não cite nome de modelo no código; não edite o teste.
