# Quíron mede a memória do Mac e decide quando frear

## Causa (provada em 22/12/2026)
Travamento de 21/12/2026 19:22 (`configd` e `WindowServer` sem responder; o macOS derrubou a sessão).
- O phi4:14b prendeu 9,9 GiB de memória da GPU; o total preso era 11,9 dos 16 GiB. Os outros ~450 processos ficaram com ~4 GiB.
- O swap já estava em 8,4 GB. A thread do `configd` estava parada esperando a `VM_swapout` do kernel.
- `memory_critical … nada ejetado` saiu às 19:15:48 e às 19:17:36: o vigia viu e não pôde agir, porque a fila estava ocupada.
- O mesmo phi4 já tinha sido cortado 2 vezes para dar a vez ao Odisseu, e cada corte recarregou ~10 GB. De 315 cortes desde
  20/12, 277 foram para Odisseu/Atlas e só 33 para vídeo, que é para quem o corte foi criado (03/12/2026).

## Comportamento
Arquivo novo e pequeno. Conta os avisos de memória crítica, puxa o freio da fila (`q.frear()`, spec `quiron-freio.md`) no
2º aviso em 180 s e calcula 8 métricas com meta. Em 21/12 a regra teria freado no máximo 9 vezes; nos outros dias, 0 ou 1.
Ninguém chama este arquivo ainda: ligar é a spec `docs/specs/esteira-espera/quiron-ligar.md`.

## Tarefas

### T1 — Criar gateway/quiron_memoria.py com agir e metricas
**Arquivos:** gateway/quiron_memoria.py (novo), tests/test_quiron_memoria.py (novo, vem do git; não escreva)
**Aceite:** `git cat-file -p refs/sdlc/quiron-memoria-teste > tests/test_quiron_memoria.py && test -f gateway/quiron_memoria.py && /Users/felipeflose/Gateway/.venv/bin/python -m pytest -q tests/test_quiron_memoria.py && test "$(git hash-object tests/test_quiron_memoria.py)" = b5a57220e985f034dc9e976e16f0e9216cc3e13c && /Users/felipeflose/Gateway/.venv/bin/python -c "s=open('gateway/quiron_memoria.py').read(); assert 'while' not in s and '11434' not in s and 'subprocess' not in s" && git diff --quiet HEAD -- gateway/ai_queue.py gateway/main.py gateway/macmem.py gateway/cerbero.py`
**Nível:** pleno
**O QUE:** Módulo que decide quando frear a fila por falta de memória e devolve 8 métricas de controle.
**ASSINATURA:**
- `agir(q, agora: float) -> str | None` (id da tarefa freada)
- `metricas(agora: float, pasta=RELATORIOS) -> list[dict]` (cada um com `id`, `nome`, `valor`, `meta`, `ok`)
**EXEMPLOS:**
- `agir(q, 1000.0)` → `None`; depois `agir(q, 1108.0)` → o que `q.frear()` devolver, ex.: `"t1"`
- `agir(q, 1000.0)`; `agir(q, 1181.0)` → `None` (passou de 180 s)
- modelos na última hora: phi4, phi4, qwen, phi4 → `trocas_modelo_1h` vale `2`
**CASOS-LIMITE:**
- `q.frear()` devolve `None` → `return None`, sem auditoria
- depois de frear, a conta de avisos recomeça do zero
- valor igual à meta → `ok` é `True`
- pasta que não existe → 0 travamentos (o `glob` já devolve vazio)
**PASSOS:**
1. Topo do arquivo, exatamente:
   ```python
   from pathlib import Path

   from . import audit, db, macmem

   JANELA_S = 180
   AVISOS_PARA_FREAR = 2
   AVISOS = []
   RELATORIOS = Path("/Library/Logs/DiagnosticReports")
   PADROES = ("configd-*.ips", "WindowServer-*.ips", "panic-full-*.panic")
   ```
2. `agir`: `recentes = [a for a in AVISOS if agora - a <= JANELA_S]`; `recentes.append(agora)`; `AVISOS[:] = recentes`.
3. Se `len(AVISOS) < AVISOS_PARA_FREAR`: `return None`. Senão `task_id = q.frear()`; se for `None`: `return None`.
4. `AVISOS.clear()`; `audit.record("quiron", "freio_memoria", ref=task_id)`; `return task_id`.
5. `_eventos_24h(acao, agora)`: `db.one("SELECT COUNT(*) AS n FROM audit_events WHERE action=? AND ts>?", (acao, agora - 86400))["n"]`.
6. `_trocas_1h(agora)`: `linhas = db.query("SELECT model FROM ai_tasks WHERE started_at>? AND model NOT LIKE ? ORDER BY started_at", (agora - 3600, "nvidia/%"))`;
   `modelos = [x["model"] for x in linhas]`; devolva `sum(1 for a, b in zip(modelos, modelos[1:]) if a != b)`.
7. `_travamentos_7d(agora, pasta)`: junte os arquivos de `Path(pasta).glob(padrao)` para cada `padrao` de `PADROES` e conte os que têm
   `agora - p.stat().st_mtime <= 7 * 86400`.
8. `metricas`: `mem = macmem.estado()` e uma lista de `(id, nome, valor, sinal, meta)`, nesta ordem:
   - `travamentos_7d`, "Travamentos do Mac em 7 dias", `_travamentos_7d(agora, pasta)`, `<=`, 0
   - `critico_sem_alivio_24h`, "Memória crítica sem alívio em 24 h", `_eventos_24h("memory_critical", agora)`, `<=`, 0
   - `swap_gb`, "Swap em uso (GB)", `mem["swap_gb"]`, `<=`, 4.5
   - `wired_gb`, "Memória presa (GB)", `mem["wired_gb"]`, `<=`, 12.5
   - `livre_gb`, "Memória livre (GB)", `mem["livre_gb"]`, `>=`, 1.5
   - `trocas_modelo_1h`, "Trocas de modelo em 1 h", `_trocas_1h(agora)`, `<=`, 20
   - `cedeu_a_vez_24h`, "Tarefas cortadas para ceder a vez em 24 h", `_eventos_24h("cedeu_a_vez", agora)`, `<=`, 40
   - `freios_24h`, "Freios puxados em 24 h", `_eventos_24h("freio_memoria", agora)`, `<=`, 3
9. Devolva um dict por linha: `meta` é o texto `f"{sinal} {meta}"`; `ok` é `valor <= meta` se o sinal for `<=`, senão `valor >= meta`.
**NÃO FAÇA:** não use `while`, `subprocess` nem rede; não mexa em nenhum outro arquivo; não escreva o arquivo de teste (vem do git);
não mate processo nem chame o Ollama.
**A RESPOSTA NÃO É JSON**

(ensaio em 22/12/2026 num clone: 12 testes passam)

**Aplicada à mão em 22/12/2026**, exceção autorizada pelo Felipe (a esteira estava travada).
