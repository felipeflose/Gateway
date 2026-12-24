# O ramo do Hércules nasce da main

## Causa (24/12/2026)
Ramo aberto a partir do HEAD nasce do que estiver aberto na pasta principal e pode levar trabalho não aprovado.
Felipe: todo ramo nasce certo. Card pai: KAN-3290.

## Tarefas

### T1 — O ramo do Hércules nasce da main
**Arquivos:** gateway/hercules.py, tests/test_ramo_main_hercules.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/ramo-main-hercules > tests/test_ramo_main_hercules.py && .venv/bin/python -m pytest -q tests/test_ramo_main_hercules.py tests/test_hercules.py && test "$(git hash-object tests/test_ramo_main_hercules.py)" = "a0ebd0f303a740b43a219ad61447d62eadc27e4b"`
**Nível:** junior
**O QUE:** os dois `worktree add` partem de `main`.
**ASSINATURA:** nenhuma função pública muda
**EXEMPLOS:**
- pasta principal em `feature/x` → o ramo novo parte da `main`
**CASOS-LIMITE:** nenhum.
**PASSOS:** responda só com os blocos abaixo, sem escrever nada depois do último `=== fim ===`.

=== EDITAR gateway/hercules.py ===
<<<<
    if _git("worktree", "add", "-B", ramo, str(pasta), "HEAD").returncode != 0:
====
    if _git("worktree", "add", "-B", ramo, str(pasta), "main").returncode != 0:
>>>>
=== fim ===
=== EDITAR gateway/hercules.py ===
<<<<
        p = _git("worktree", "add", "-b", ramo, str(pasta), "HEAD")
====
        p = _git("worktree", "add", "-b", ramo, str(pasta), "main")
>>>>
=== fim ===

**NÃO FAÇA:** não mude outra linha; não edite o teste.
