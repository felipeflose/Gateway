# Cérbero sem barulho: só registra autocura quando fez alguma coisa

**Espera:** só vai para `docs/specs/esteira/` depois que `suite-verde-maturidade.md` estiver aplicada (a suíte vermelha barra o merge).

## Causa (medida em 22/12/2026)
- Em 3 dias, a meta de memória do Cérbero gerou 141 registros de "autocura", todos com 0 ações; a de espera na fila, 139 de 141.
- São ~15 mil linhas por dia na auditoria, todas `ok`, que escondem o problema real.
- Memória com a fila ocupada agora é do Quíron (`gateway/quiron_memoria.py`).

## Comportamento
- Ação de meta que devolve `None` não vira registro nem linha de auditoria.
- O Cérbero devolve `None` quando não fez nada e deixa de forçar ejeção pela meta de memória. A meta continua no painel, e a ronda
  continua ejetando modelo com a fila ociosa.

## Tarefas

### T1 — Autocura sem ação não vira registro
**Arquivos:** gateway/panteao.py, gateway/cerbero.py, tests/test_cerbero_sem_barulho.py (novo, vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/cerbero-sem-barulho-teste > tests/test_cerbero_sem_barulho.py && /Users/felipeflose/Gateway/.venv/bin/python -m pytest -q tests/test_cerbero_sem_barulho.py tests/test_cerbero.py tests/test_panteao.py && test "$(git hash-object tests/test_cerbero_sem_barulho.py)" = f88d09098bf0e21c421ba1189b805f320b79bafc && test "$(git diff --numstat HEAD -- gateway/cerbero.py gateway/panteao.py | cut -f1,2 | tr '\n' ' ')" = "$(printf '9\t5 5\t1 ')"`
**Nível:** senior
**O QUE:** Autocura que não fez nada deixa de ser registrada.
**ASSINATURA:** `_fez(texto: str, acoes: list) -> str | None` em `gateway/cerbero.py`
**EXEMPLOS:**
- `_fez("Destravou fila", [])` → `None`
- `_fez("Destravou fila", [{}, {}])` → `"Destravou fila (2 ações)"`
**CASOS-LIMITE:** ação devolve `None` → `tentativas[id] = "nada a corrigir"`, sem registro; meta crítica continua indo para o N2
**PASSOS:** faça estas trocas, exatamente:
```diff
diff --git a/gateway/cerbero.py b/gateway/cerbero.py
index 8f077ee..2c7aa8d 100644
--- a/gateway/cerbero.py
+++ b/gateway/cerbero.py
@@ -987,2 +987,7 @@ def _registrar_cooldown_pull(mod: str) -> None:
 
+def _fez(texto: str, acoes: list) -> str | None:
+    """Texto da autocura com a contagem; None quando nada foi feito (não vira registro)."""
+    return f"{texto} ({len(acoes)} ações)" if acoes else None
+
+
 def cuidar_das_metricas(agora: float | None = None, *, prometeu_fn: Callable[[], dict] | None = None) -> dict:
@@ -1002,3 +1007,3 @@ def cuidar_das_metricas(agora: float | None = None, *, prometeu_fn: Callable[[],
             if (now_p - _ULTIMO_PROMETEU_TS) < 600.0:
-                return "Prometeu já recalibrou nos últimos 10 min (cooldown ativo)"
+                return None
             _ULTIMO_PROMETEU_TS = now_p
@@ -1012,6 +1017,5 @@ def cuidar_das_metricas(agora: float | None = None, *, prometeu_fn: Callable[[],
         "taxa_timeout_24h": _chamar_prometeu,
-        "espera_p95_s": lambda _i: f"Destravou fila e limpou zumbis ({len(destravar_fila()) + len(limpar_zumbis_fila())} ações)",
-        "fila_profundidade": lambda _i: f"Destravou fila e limpou reservas ({len(destravar_fila()) + len(liberar_reservas_expiradas())} ações)",
-        "latencia_media_s": lambda _i: f"Forçou limpeza de RAM/anti-2-modelos ({len(gerir_memoria_ram(forcar=True))} ações)",
-        "margem_memoria_16gb": lambda _i: f"Forçou liberação preventiva de RAM ({len(gerir_memoria_ram(forcar=True))} ações)",
+        "espera_p95_s": lambda _i: _fez("Destravou fila e limpou zumbis", destravar_fila() + limpar_zumbis_fila()),
+        "fila_profundidade": lambda _i: _fez("Destravou fila e limpou reservas", destravar_fila() + liberar_reservas_expiradas()),
+        "latencia_media_s": lambda _i: _fez("Forçou limpeza de RAM/anti-2-modelos", gerir_memoria_ram(forcar=True)),
     }
diff --git a/gateway/panteao.py b/gateway/panteao.py
index c68baf3..f9eb684 100644
--- a/gateway/panteao.py
+++ b/gateway/panteao.py
@@ -601,3 +601,7 @@ def cuidar_slos(
             try:
-                res_txt = str(fn(item) or "autocura executada")
+                res = fn(item)
+                if res is None:
+                    tentativas[item["id"]] = "nada a corrigir"
+                    continue
+                res_txt = str(res or "autocura executada")
                 tentativas[item["id"]] = res_txt
```
**NÃO FAÇA:** não mexa em `gerir_memoria_ram`, `rodar_ciclo` nem `metricas_fila_ia`; não tire a meta `margem_memoria_16gb` da lista de
metas; não escreva o arquivo de teste (vem do git); não use `while`.
**A RESPOSTA NÃO É JSON**

(ensaio em 22/12/2026 num clone: com a mudança os testes passam; sem ela, 4 failed)
