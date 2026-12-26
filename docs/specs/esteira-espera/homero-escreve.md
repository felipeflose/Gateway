# Homero 2: escrever as fichas que faltam

**Depois de:** `homero-ficha.md`

## Tarefas

### T1 — gateway/homero.py
**Arquivos:** gateway/homero.py (novo), tests/test_homero.py (novo, vem do git; não escreva)
**Aceite:** `test -f gateway/homero.py && git cat-file -p refs/sdlc/homero-teste > tests/test_homero.py && /Users/felipeflose/Gateway/.venv/bin/python -m pytest -q tests/test_homero.py && test "$(git hash-object tests/test_homero.py)" = 1a6da5e94dc2dd5912b4efa0ad035eb0d1df485b`
**Nível:** pleno
**O QUE:** achar os personagens sem ficha, pedir cada uma ao Claude pela fila e guardar no banco
**ASSINATURA:** `EXTRAS` (dict) · `CHAVE = "homero_ficha:"` · `personagens()` → dict · `rodar(pedir=None, limite=5)` → lista de ids
· `indice()` → dict · `livro()` → Response · `router` · `start_worker()`
**EXEMPLOS:**
- `personagens()["cerbero"]` → `{"nome": "Cérbero", "mito": ..., "papel": ...}`
- `indice()` → `{"total": 1, "escritas": ["zz"], "faltam": []}`
- `livro().body` → `"# Zz\n\n## O mito..."` (media_type `text/markdown`)
**CASOS-LIMITE:** Zeus nega → para a rodada; `pedir` levanta exceção → para a rodada; resposta com seção faltando → não salva
**PASSOS:**
1. Imports: `json, logging, threading, time`; `from pathlib import Path`; `from fastapi import APIRouter, Response`;
   `from . import ai_queue, claude_fila, db, homero_ficha, panteao, relacoes, semideuses, zeus_haiku, zeus_ordem, zeus_porta`.
2. `EXTRAS = json.loads((Path(__file__).resolve().parent.parent / "docs/homero/extras.json").read_text())`.
3. `personagens()`, um dict novo: para `i, v` em `panteao.PANTEAO.items()`: `p[i] = {"nome": v["nome"], "mito": v["historia"],
   "papel": v["dominio"]}` e `p[v["n2_id"]] = {"nome": v["n2_nome"], "mito": v["n2_epiteto"], "papel": v["relacao_n2"]}`.
   Depois, para `semideuses.SEMIDEUSES`: nome `v["nome"]`, mito `v["historia"]`, papel `v["dominio"]`.
   Por último `p.update(EXTRAS)`.
4. `_fatos(i, d)`: `mito`, `papel`; `relacoes` = `", ".join(f"{r['com']} ({r['servico']})" for r in relacoes.de(i))`;
   `numeros` = contagem de `db.one("SELECT COUNT(*) AS n FROM ai_tasks WHERE category=?", (i,))` e de
   `atlas_delegacoes WHERE origem=?`, em uma frase; cada consulta num `try/except` que vale 0.
5. `_pedir(prompt)`: `ok, porque = claude_fila.pode_usar()`; se não ok, `raise RuntimeError(porque)`. Dentro de
   `with zeus_porta.ja_autorizado():` faça `t = ai_queue.get_queue().submit(zeus_haiku.ADMIN, kind="generate",
   model="claude/sonnet", payload={"prompt": prompt}, title="Homero: ficha de personagem", caller="homero")`;
   devolva `t.future.result(timeout=claude_fila.TEMPO_S)["response"]`.
6. `rodar`: `pedir = pedir or _pedir`. Laço `for` sobre os ids de `personagens()` sem `db.kv_get(CHAVE + i)`,
   cortados em `limite`. Para cada um: `ordem = zeus_ordem.perguntar("homero", f"Escrever a ficha de {d['nome']} com o Claude,
   mandando mito, papel e contagens, sem dado pessoal")`; se `not ordem["aprova"]`: `break`. `try` de
   `pedir(homero_ficha.montar_prompt(d["nome"], _fatos(i, d)))`, no `except Exception` logue e `break`. Se
   `homero_ficha.faltando(texto)`: `continue`. Senão `db.kv_set(CHAVE + i, texto)` e guarde o id.
7. Rotas: `router = APIRouter()`; `@router.get("/v1/homero") def indice()`; `@router.get("/v1/homero.md") def livro()`
   junta `f"# {d['nome']}\n\n{ficha}"` dos que têm ficha, separados por `"\n\n"`.
8. `start_worker()`: se `not panteao.ativo()`, `return`. Senão uma `threading.Thread(daemon=True)` que, em `while True`,
   faz `time.sleep(600)` e `rodar()` dentro de `try/except Exception` com log.
**NÃO FAÇA:** não grave arquivo; não chame Ollama nem o `claude` direto; nenhum outro arquivo.
