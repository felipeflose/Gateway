# O ramo do Iolau nasce da main

## Causa (24/12/2026)
Ramo aberto a partir do HEAD nasce do que estiver aberto na pasta principal e pode levar trabalho não aprovado.
Felipe: todo ramo nasce certo. Card pai: KAN-3290.

## Tarefas

### T1 — O ramo do Iolau nasce da main
**Arquivos:** gateway/iolau.py, tests/test_ramo_main_iolau.py (novo)
**Aceite:** `git cat-file -p refs/sdlc/ramo-main-iolau > tests/test_ramo_main_iolau.py && .venv/bin/python -m pytest -q tests/test_ramo_main_iolau.py tests/test_iolau.py && test "$(git hash-object tests/test_ramo_main_iolau.py)" = "a8d7d547576d9ae09bcf1c750e08a31b468f7978"`
**Nível:** junior
**O QUE:** os dois `worktree add` partem de `main`.
**ASSINATURA:** nenhuma função pública muda
**EXEMPLOS:**
- pasta principal em `feature/x` → o ramo novo parte da `main`
**CASOS-LIMITE:** nenhum.
**PASSOS:** responda só com os blocos abaixo, sem escrever nada depois do último `=== fim ===`.

=== EDITAR gateway/iolau.py ===
<<<<
    ramo = f"iolau/esp-{tid}-{uuid.uuid4().hex[:4]}"
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    p = _git("worktree", "add", "-b", ramo, str(pasta), "HEAD")
====
    ramo = f"iolau/esp-{tid}-{uuid.uuid4().hex[:4]}"
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    p = _git("worktree", "add", "-b", ramo, str(pasta), "main")
>>>>
=== fim ===
=== EDITAR gateway/iolau.py ===
<<<<
    ramo, pasta = f"iolau/{iid}", hercules.OBRA / f"iolau-{iid}"
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    p = _git("worktree", "add", "-b", ramo, str(pasta), "HEAD")
====
    ramo, pasta = f"iolau/{iid}", hercules.OBRA / f"iolau-{iid}"
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    p = _git("worktree", "add", "-b", ramo, str(pasta), "main")
>>>>
=== fim ===

**NÃO FAÇA:** não mude outra linha; não edite o teste.
