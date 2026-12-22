# Bloqueio da fila de IA por memória — nunca falha "memória insuficiente"

A fila `/v1/ai/generate`, `/v1/ai/chat`, etc. nunca devolve erro 500/502 por falta de RAM. Se não couber o modelo pedido:

1. Descarrega modelos ociosos (LRU, respeitando `ttl_s` das reservas ativas em `modelo_reservas`)
2. Bloqueia a tarefa na fila com `status: "queued"` e `blocked_reason: "waiting_memory"` — **não falha**
3. Só recusa (429 com `retry_after`) se soma das reservas ativas + modelo pedido > RAM total do Mac
4. Worker **não pula** para a próxima tarefa — espera liberar
5. Métrica exposta: `GET /v1/mem/estado` → `{livre_gb, reservado_gb, modelos_carregados: [{modelo, gb, reserva_id?, ultimo_uso}], fila_bloqueada: n}`
6. Timeout configurável: `AI_QUEUE_MAX_WAIT_S` (padrão 30 min). Se estourar → 504 com detalhe, não 500

## Tarefas

### T1 — LRU de modelos ociosos para descarregar (sem reserva ativa, > 5 min sem uso)
**Arquivos:** gateway/ai_queue.py, tests/test_ai_queue.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_ai_queue.py -k "ocioso_lru"`
**Nível:** pleno
**O QUE:** Função que lista modelos carregados no Ollama (`/api/ps`) e decide quais podem ser ejetados: sem reserva ativa em `modelo_reservas` (ttl_s > agora) e último uso na fila há > 5 min.
**ASSINATURA:**
- `modelos_ejetaveis(q: AIQueue) -> list[dict]` → `[{"modelo": str, "gb": float, "ultimo_uso": float, "sem_reserva": True}]`
**EXEMPLOS:**
- Modelo carregado há 10 min, sem reserva, sem tarefa na fila → elegível
- Modelo carregado há 2 min, sem reserva → **não** elegível
- Modelo com reserva ativa (ttl_s > agora) → **não** elegível (protegido)
- Modelo core (`qwen2.5:0.5b`, `nomic-embed-text`, etc.) → **não** elegível
**CASOS-LIMITE:**
- Reserva vencida (ttl_s < agora) → conta como sem reserva
- Modelo em uso na tarefa ativa (`_active`) → **não** elegível
- Modelo com tarefa na fila (`_heap` status queued) → **não** elegível
**PASSOS:**
1. Em `gateway/ai_queue.py`, adicione `MODELO_OCIOSO_MIN = 300` (5 min em segundos) como constante.
2. Implemente `modelos_ejetaveis(self) -> list[dict]` que:
   - Chama `self.loaded_models()` para pegar modelos na VRAM
   - Para cada, busca `ultimo_uso` = max(`_last_model` se igual, tasks no `_heap` com mesmo modelo, tarefa ativa)
   - Consulta `db.query("SELECT id, ate FROM modelo_reservas WHERE fim IS NULL AND model IN (?, ?) AND ate > ?", (model, base, time.time()))` — se houver linha, tem reserva ativa
   - Filtra: `sem_reserva = True`, `ultimo_uso < agora - MODELO_OCIOSO_MIN`, não está em `PROTECTED_CORE_MODELS`, não é `_active.model`, não tem task no `_heap` com mesmo modelo
   - Retorna lista com `modelo`, `gb` (size_vram_gb), `ultimo_uso`, `sem_reserva`
3. Em `tests/test_ai_queue.py`, adicione testes cobrindo: modelo ocioso elegível, modelo com reserva protegido, modelo core protegido, modelo em uso protegido, modelo na fila protegido.

**NÃO FAÇA:** não altere `gateway/disco.py` nem `gateway/macmem.py`; não use `while`.

### T2 — `_guardar_memoria` bloqueia a tarefa em vez de falhar
**Arquivos:** gateway/ai_queue.py, tests/test_ai_queue.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_ai_queue.py -k "bloqueia_memoria"`
**Nível:** senior
**O QUE:** Modificar `_guardar_memoria` para, quando não couber o modelo:
1. Chamar `modelos_ejetaveis()` e ejetar LRU (ordenar por `ultimo_uso` crescente)
2. Se ainda não couber: verificar se `reservas_ativas_gb + precisa_gb > total_gb` → se sim, levantar erro 429-type (vai virar 429 na rota)
3. Senão: marcar task com `status = "queued"`, `blocked_reason = "waiting_memory"`, `mem_wait_start = time.time()`, devolver para o topo da fila (heapq.heappush), **não falhar**
4. Worker (`_loop`) vê `blocked_reason == "waiting_memory"` → espera (cond.wait) em vez de pegar próxima
**ASSINATURA:** (modifica método existente `_guardar_memoria`)
**EXEMPLOS:**
- RAM livre 2 GB, modelo precisa 7 GB, tem 2 modelos ociosos de 4 GB cada → ejeta os 2, carrega, roda
- RAM livre 2 GB, modelo precisa 7 GB, tem 1 modelo ocioso de 4 GB, reserva ativa 3 GB → 2+4=6 < 7, mas reservas(3)+precisa(7)=10 ≤ total(16) → bloqueia task, espera reserva acabar
- RAM livre 2 GB, modelo precisa 12 GB, reservas ativas 6 GB → 6+12=18 > 16 total → recusa 429
**CASOS-LIMITE:**
- `GATEWAY_MEM_GUARD=0` (testes) → comportamento atual (falha se não couber)
- Task já com `blocked_reason` não entra de novo (evita loop)
- `AI_QUEUE_MAX_WAIT_S` configurável via `os.environ.get("AI_QUEUE_MAX_WAIT_S", 1800)` (30 min)
- Se timeout estourar → task `status = "failed"`, `error = "timeout esperando memória (> 30 min)"`, devolve 504 na rota
**PASSOS:**
1. Adicione constantes: `MODELO_OCIOSO_MIN = 300`, `MAX_WAIT_S = int(os.environ.get("AI_QUEUE_MAX_WAIT_S", "1800"))`.
2. Em `_guardar_memoria`, antes do `raise RuntimeError("memória do Mac insuficiente")`:
   - Chame `ejetaveis = self.modelos_ejetaveis()` ordenados por `ultimo_uso`
   - Para cada em `ejetaveis`: `self.evict(m["modelo"])`, aguarde `macmem.cabe(precisa)` ficar True
   - Se couber após ejeções → retorne (continua normal)
   - Se ainda não couber: calcule `reservas_gb = sum(r["gb"] for r in self._reservas_ativas())`, `total_gb = macmem.estado()["total_gb"]`
   - Se `reservas_gb + precisa > total_gb`: levante `MemoriaInsuficienteTotal(reservas_gb, precisa, total_gb)` (nova exception)
   - Senão: `t.status = "queued"`, `t.blocked_reason = "waiting_memory"`, `t.mem_wait_start = time.time()`, `t.meta["memoria"] = "bloqueado esperando memória"`, `heapq.heappush(self._heap, t)` (topo da fila), `return` (não executa)
3. Em `_loop`, antes de `heappop`: se `_heap` e `_heap[0].get("blocked_reason") == "waiting_memory"` → `self._cond.wait(timeout=5)` e continue (não pop)
4. No `cond.wait` do `_loop`, adicione notificação quando reserva acaba (`liberar_memoria` já faz `notify_all`)
5. Crie exception `class MemoriaInsuficienteTotal(Exception):` com campos `reservas_gb`, `precisa_gb`, `total_gb`
6. Em `tests/test_ai_queue.py`, adicione testes: ejeção LRU funciona, bloqueio quando reservas ativas, recusa 429 quando total excedido, timeout 504.

**NÃO FAÇA:** não remova a lógica de `num_ctx` reduction existente; não use `while` para espera (use `cond.wait`).

### T3 — Endpoint `GET /v1/mem/estado` e integração na rota
**Arquivos:** gateway/main.py, gateway/ai_queue.py, tests/test_ai_queue.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_ai_queue.py -k "mem_estado"`
**Nível:** pleno
**O QUE:** Expor métrica de memória e integrar exceção `MemoriaInsuficienteTotal` para virar 429 com `retry_after`.
**ASSINATURA:**
- `AIQueue.mem_estado() -> dict`
- Rota `GET /v1/mem/estado` (auth.require_app)
**EXEMPLOS:**
- `GET /v1/mem/estado` → `{"livre_gb": 4.2, "reservado_gb": 3.0, "modelos_carregados": [{"modelo": "qwen2.5:7b", "gb": 4.8, "reserva_id": null, "ultimo_uso": 1234567890.0}], "fila_bloqueada": 2}`
**CASOS-LIMITE:**
- `reserva_id` vem de `_reservas` (mem_lease) se o modelo for o que a reserva está segurando
- `ultimo_uso` = timestamp do último uso na fila (task ativa, heap, ou `_last_model`)
- `fila_bloqueada` = count de tasks no heap com `blocked_reason == "waiting_memory"`
**PASSOS:**
1. Em `gateway/ai_queue.py`, adicione método `mem_estado(self) -> dict`:
   - `livre_gb = macmem.estado()["livre_gb"]`
   - `reservado_gb = sum(r["gb"] for r in self._reservas_ativas())`
   - `modelos_carregados`: para cada em `self.loaded_models()`, ache `reserva_id` se houver reserva ativa para aquele modelo (match por nome/base), `ultimo_uso` = max timestamp de uso
   - `fila_bloqueada = sum(1 for t in self._heap if getattr(t, "blocked_reason", "") == "waiting_memory")`
2. Em `gateway/main.py`, adicione rota:
   ```python
   @app.get("/v1/mem/estado")
   def mem_estado(a: dict = Depends(auth.require_app)):
       return _q().mem_estado()
   ```
3. Em `_ai_submit` (main.py), capture `ai_queue.MemoriaInsuficienteTotal` e retorne:
   ```python
   except ai_queue.MemoriaInsuficienteTotal as e:
       return JSONResponse({"ok": False, "error": "memória total insuficiente", "reservas_gb": e.reservas_gb, "precisa_gb": e.precisa_gb, "total_gb": e.total_gb, "retry_after": 60}, status_code=429)
   ```
4. Em `_ai_submit`, capture timeout de espera (task com `status == "failed"` e error contendo "timeout esperando memória") → 504.
5. Em `tests/test_ai_queue.py`, adicione teste para `mem_estado` e para retorno 429/504.

**NÃO FAÇA:** não exija admin no endpoint; não quebre rotas existentes.

### T4 — Teste de aceitação integrado (cenário completo)
**Arquivos:** tests/test_ai_queue.py
**Aceite:** `.venv/bin/python -m pytest -q tests/test_ai_queue.py -k "aceitacao_memoria"`
**Nível:** senior
**O QUE:** Teste que simula o cenário do requisito: enche RAM com modelos grandes, manda 3 jobs simultâneos pedindo qwen2.5vl:7b (~7 GB cada), verifica que Job 1 roda, Jobs 2 e 3 ficam "queued"/"waiting_memory", quando Job 1 termina Job 2 entra, depois Job 3, zero erros 500/502.
**ASSINATURA:** (teste de integração)
**EXEMPLOS:**
- Mock `macmem.cabe` e `macmem.estado` para simular RAM de 16 GB
- Mock `loaded_models` para retornar modelos que "ocupam" RAM
- Submit 3 tasks simultâneas com mesmo modelo grande
- Verificar sequência de execução e status
**CASOS-LIMITE:**
- Jobs 2 e 3 nunca vão para "failed" por memória
- Ordem FIFO respeitada dentro da mesma prioridade
- Métrica `fila_bloqueada` reflete corretamente
**PASSOS:**
1. Em `tests/test_ai_queue.py`, crie classe `FakeOllamaMemoria` que simula `/api/ps` com modelos carregados e `/api/tags` com tamanhos.
2. Mock `macmem.cabe` para retornar `False` até que modelos sejam ejetados.
3. Mock `macmem.estado` para retornar `{"livre_gb": X, "total_gb": 16, "nivel": 1, "nome": "normal"}`.
4. Submeta 3 tasks com `wait=False` para não travar o teste.
5. Avance o worker manualmente ou use threading para verificar estados intermediários.
6. Assert: task1 `completed`, task2 e task3 `queued` com `blocked_reason="waiting_memory"`, `mem_estado()["fila_bloqueada"] == 2`.
7. Simule fim da task1 (libere memória), verifique task2 vira `running`, depois `completed`.
8. Repita para task3.
9. Verifique zero erros 500/502 no processo.

**NÃO FAÇA:** não use `time.sleep` longo; use `cond.wait` com timeout curto ou avance o loop manualmente.