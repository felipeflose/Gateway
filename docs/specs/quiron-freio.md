# Freio da fila: soltar o modelo com tarefa rodando, e agente interno não corta ninguém

## Causa (provada em 22/12/2026)
Travamento de 21/12/2026 19:22 (`configd` e `WindowServer` sem responder; o macOS derrubou a sessão).
- O phi4:14b prendeu 9,9 GiB de memória da GPU; o total preso era 11,9 dos 16 GiB. Os outros ~450 processos ficaram com ~4 GiB.
- O swap já estava em 8,4 GB. A thread do `configd` estava parada esperando a `VM_swapout` do kernel.
- `memory_critical … nada ejetado` saiu às 19:15:48 e às 19:17:36: o vigia viu e não pôde agir, porque a fila estava ocupada.
- O mesmo phi4 já tinha sido cortado 2 vezes para dar a vez ao Odisseu, e cada corte recarregou ~10 GB. De 315 cortes desde
  20/12, 277 foram para Odisseu/Atlas e só 33 para vídeo, que é para quem o corte foi criado (03/12/2026).

## Comportamento
- `frear()` corta a tarefa local em curso, ejeta o modelo, devolve a tarefa para a fila e dá até 60 s de respiro. A tarefa não se
  perde: quem chamou continua esperando. No máximo 2 freios por tarefa, para ela não ficar sem andar.
- Odisseu e Atlas não cortam mais a tarefa de ninguém: esperam a vez. Vídeo (P0/P1) continua cortando.

## Tarefas

### T1 — frear() na fila e NAO_TOMA_A_VEZ
**Arquivos:** gateway/ai_queue.py, tests/test_quiron_freio.py (novo, vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/quiron-freio-teste > tests/test_quiron_freio.py && /Users/felipeflose/Gateway/.venv/bin/python -m pytest -q tests/test_quiron_freio.py tests/test_ai_queue.py tests/test_cerbero.py && test "$(git hash-object tests/test_quiron_freio.py)" = 92bed3aaba2ad9603500344316c8a47f6ce16970 && test "$(git diff --numstat HEAD -- gateway/ai_queue.py | cut -f1,2)" = "$(printf '23\t2')"`
**Nível:** senior
**O QUE:** Método que corta a tarefa em curso para soltar memória, e regra de quem pode tomar a vez.
**ASSINATURA:** `AIQueue.frear(self) -> Optional[str]` (id da tarefa cortada)
**EXEMPLOS:**
- nada rodando → `None`
- tarefa local rodando → devolve o `task_id`, `t.meta["freios"] == 1`, e a tarefa volta para a fila e termina depois
- fundo rodando e só Odisseu P1 esperando → `_deve_ceder` é `False`; com vídeo P1 esperando → `True`
**CASOS-LIMITE:** transcrição, modelo `nvidia/...` ou tarefa com 2 freios → `return None`
**PASSOS:** três EDITAR em `gateway/ai_queue.py`, exatamente:
1. ```
   <<<<
               return any(q.status == "queued" and q.priority <= self.CEDER_URGENTE for q in self._heap)
   ====
               return any(q.status == "queued" and q.priority <= self.CEDER_URGENTE and q.category not in self.NAO_TOMA_A_VEZ
                          for q in self._heap)

       # Quíron, 21/12/2026: o Mac travou com o phi4 (10 GB presos) rodando e a fila sem poder ejetar nada.
       NAO_TOMA_A_VEZ = ("odisseu", "atlas")   # agente interno espera a tarefa acabar; o corte é para o vídeo
       FREIO_MAX = 2
       FREIO_RESPIRO_S = 60.0

       def frear(self) -> Optional[str]:
           """Pede para cortar a tarefa local que está rodando, soltar o modelo e devolver a tarefa para a fila."""
           with self._lock:
               t = self._active
               if t is None or t.kind == "transcribe" or nvidia_api.eh_remoto(t.model):
                   return None
               if int(t.meta.get("freios", 0)) >= self.FREIO_MAX:
                   return None
               t.meta["freios"] = int(t.meta.get("freios", 0)) + 1
               t.meta["freio_pedido"] = True
               return t.task_id
   >>>>
   ```
2. ```
   <<<<
                           if self._deve_ceder(t):
   ====
                           if t.meta.get("freio_pedido") or self._deve_ceder(t):
   >>>>
   ```
3. ```
   <<<<
           agora_d = time.time()
           t.meta["cedeu"]
   ====
           agora_d = time.time()
           if t.meta.pop("freio_pedido", None):
               self.evict(model)
               self._respiro_ate = agora_d + self.FREIO_RESPIRO_S
           t.meta["cedeu"]
   >>>>
   ```
**NÃO FAÇA:** não mexa em `_guardar_memoria`, `evict`, `CEDER_MAX` nem em outro método (o Aceite confere que o diff é 23 linhas a
mais e 2 a menos); não use `while`; não escreva o arquivo de teste (vem do git).
**A RESPOSTA NÃO É JSON**

(ensaio em 22/12/2026 num clone: com os EDITAR os 5 testes passam; sem eles, 5 failed)

**Aplicada à mão em 22/12/2026**, exceção autorizada pelo Felipe (a esteira estava travada).
