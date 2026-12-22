# Quíron assume a memória do Mac (ligar)

**Espera:** só vai para `docs/specs/esteira/` depois que `quiron-memoria.md` e `quiron-freio.md` estiverem aplicadas no main.

## Causa (provada em 22/12/2026)
Travamento de 21/12/2026 19:22 (`configd` e `WindowServer` sem responder; o macOS derrubou a sessão).
- O phi4:14b prendeu 9,9 GiB de memória da GPU; o total preso era 11,9 dos 16 GiB. Os outros ~450 processos ficaram com ~4 GiB.
- O swap já estava em 8,4 GB. A thread do `configd` estava parada esperando a `VM_swapout` do kernel.
- `memory_critical … nada ejetado` saiu às 19:15:48 e às 19:17:36: o vigia viu e não pôde agir, porque a fila estava ocupada.
- O mesmo phi4 já tinha sido cortado 2 vezes para dar a vez ao Odisseu, e cada corte recarregou ~10 GB. De 315 cortes desde
  20/12, 277 foram para Odisseu/Atlas e só 33 para vídeo, que é para quem o corte foi criado (03/12/2026).

## Comportamento
- O vigia de memória (10 s) chama `quiron_memoria.agir` sempre que registra `memory_critical` sem ter ejetado nada.
- A ronda dos Semideuses (10 min) guarda as 8 métricas em `quiron_memoria_hist` (288 pontos, 2 dias).
- Travamento novo do Mac vira delegação crítica ao N2, uma vez só.
- `GET /v1/quiron/memoria` mostra as métricas e o histórico.

## Tarefas

### T1 — Ligar o Quíron no vigia, na ronda e na rota
**Arquivos:** gateway/quiron_memoria.py, gateway/main.py, gateway/semideuses.py, tests/test_quiron_ligado.py (novo, vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/quiron-ligado-teste > tests/test_quiron_ligado.py && /Users/felipeflose/Gateway/.venv/bin/python -m pytest -q tests/test_quiron_ligado.py tests/test_quiron_memoria.py tests/test_memoria_critica_nao_vira_erro_tartaro.py tests/test_semideuses.py && test "$(git hash-object tests/test_quiron_ligado.py)" = 69fe59bce37c4df9966d659c38d8f3526800c3c3 && test "$(git diff --numstat HEAD -- gateway/main.py gateway/semideuses.py | cut -f1,2 | tr '\n' ' ')" = "$(printf '8\t0 6\t1 ')"`
**Nível:** senior
**O QUE:** Ligar as funções do Quíron em quem já vigia a memória e mostrar as métricas.
**ASSINATURA:** `ronda(agora: float, pasta=RELATORIOS) -> dict` (id da métrica → valor), no fim de `gateway/quiron_memoria.py`
**EXEMPLOS:**
- histórico com 400 pontos → depois da ronda, 288, com o novo no fim
- `travamentos_7d` foi de 0 para 1 → uma chamada a `atlas.criar_delegacao`; na ronda seguinte (1 e 1), nenhuma
**CASOS-LIMITE:** histórico vazio → guarda o ponto e não delega; erro na ronda não derruba a vigilância dos Semideuses
**PASSOS:** acrescente no fim de `gateway/quiron_memoria.py` e faça os EDITAR, exatamente:
```diff
diff --git a/gateway/main.py b/gateway/main.py
index 2b8efad..33572d4 100644
--- a/gateway/main.py
+++ b/gateway/main.py
@@ -1082,2 +1082,8 @@ def post_audit_log(body: dict = Body(...), a: dict = Depends(auth.require_app)):
 
+@app.get("/v1/quiron/memoria")
+def quiron_memoria_estado(a: dict = Depends(auth.require_app)):
+    from . import quiron_memoria
+    return {"metricas": quiron_memoria.metricas(time.time()), "historico": db.kv_get("quiron_memoria_hist") or []}
+
+
 # ======================= vigia =======================
@@ -1100,2 +1106,4 @@ def _mem_loop():
                                  error="memory_critical: RAM baixa e swap pesado com fila ocupada (nada ejetado)")
+                    from . import quiron_memoria
+                    quiron_memoria.agir(_q(), time.time())
                 critico = True
diff --git a/gateway/quiron_memoria.py b/gateway/quiron_memoria.py
index 02a50c2..6de26d6 100644
--- a/gateway/quiron_memoria.py
+++ b/gateway/quiron_memoria.py
@@ -57 +57,21 @@ def metricas(agora, pasta=RELATORIOS):
             for i, n, v, sinal, meta in linhas]
+
+
+def ronda(agora, pasta=RELATORIOS):
+    valores = {m["id"]: m["valor"] for m in metricas(agora, pasta)}
+    hist = db.kv_get("quiron_memoria_hist") or []
+    if hist and valores["travamentos_7d"] > hist[-1]["valores"]["travamentos_7d"]:
+        from . import atlas
+        atlas.criar_delegacao(
+            alvo="quiron:memoria",
+            titulo="Mac travou de novo por falta de memória",
+            acao_pedida="Ler o relatório novo em /Library/Logs/DiagnosticReports e dizer por que o freio do Quíron não bastou.",
+            contexto=str(valores),
+            prioridade="critica",
+            app="gateway",
+            arquivos_sugeridos="gateway/quiron_memoria.py, gateway/ai_queue.py, gateway/macmem.py",
+            origem="semideus",
+        )
+    hist.append({"quando": agora, "valores": valores})
+    db.kv_set("quiron_memoria_hist", hist[-288:])
+    return valores
diff --git a/gateway/semideuses.py b/gateway/semideuses.py
index 99efe66..f7bf6cc 100644
--- a/gateway/semideuses.py
+++ b/gateway/semideuses.py
@@ -141,3 +141,3 @@ SEMIDEUSES: dict[str, dict[str, Any]] = {
         "filiacao": "Filho de Cronos e da oceânide Filira",
-        "dominio": "Plataforma Gateway, Fila de IA, WhatsApp, Catálogo, Esteira e Panteão",
+        "dominio": "Plataforma Gateway, Fila de IA, WhatsApp, Catálogo, Esteira, Panteão e Memória do Mac",
         "historia": (
@@ -1529,2 +1529,7 @@ def rodar_vigilancia_semideuses() -> dict[str, Any]:
                 resultados[app] = {"status": "erro", "erro": str(e)[:120]}
+        try:
+            from . import quiron_memoria
+            quiron_memoria.ronda(time.time())
+        except Exception as e:
+            log.warning("Ronda de memória do Quíron falhou: %s", e)
         db.kv_set("semideuses_ultima_vigilia", {"quando": time.time(), "resultados": resultados})
```
**NÃO FAÇA:** não mude `agir` nem `metricas`; não mexa em outro trecho de `main.py` e `semideuses.py`; não use `while`; não escreva o
arquivo de teste (vem do git).
**A RESPOSTA NÃO É JSON**

(ensaio em 22/12/2026 num clone: 8 testes passam)

**Aplicada à mão em 22/12/2026**, exceção autorizada pelo Felipe (a esteira estava travada).
