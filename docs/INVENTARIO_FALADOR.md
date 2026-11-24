# Inventário do Falador (Fase 0) — 2026-11-24

## WhatsApp
**Quem sobe/mata a ponte (desligar na virada):**
- `backend/main.py:276-295` — supervisor que sobe `backend/whatsapp_bridge.mjs` se a 3051 não responder.
- `scripts/auto_heal_sentinel.py:342` `fix_whatsapp_bridge()` (pkill -9 + relança) — chamado em `:621-629`.
- launchd `com.flose.falador-whatsapp` (`~/Library/LaunchAgents/com.flose.falador-whatsapp.plist`, KeepAlive).
- `start_jarvis.sh:41-43` (pkill + nohup).

**Quem chama a ponte:** `backend/whatsapp_client.py` (send-video/text/document, status), `config.py:67`
(`WHATSAPP_BRIDGE_URL`), `backend/main.py:2978` (`/api/whatsapp/status`) e `:2986` (redirect `/whatsapp`),
`core/staff_agents.py:630,2235,2273` (checa arquivo e status), `core/openmetadata_governance.py:1481` (descrição).

**Sessão:** `Falador/data/whatsapp_auth/`. Destino padrão em `.env` (`WHATSAPP_TARGET_CHAT`).
O Investigador tem ponte própria em `Investigador/bridge/whatsapp_bridge.mjs` (parada).

## Fila de IA
- `backend/ollama_queue.py` (2067 linhas), singleton `ollama_queue_manager`.
- Dependências Falador: `core/queue_auth.py` (876), `core/queue_agent.py` (401), `core/fila_negociador.py` (501),
  `core/ollama_power.py` (99), `core/store.py` (kv), `core/jury_roster.py`, `core/single_judge.py` (modelos residentes).
- 71 arquivos importam `ollama_queue_manager`; uso: `enqueue_call` 30×, `get_status` 14×, `evict_model_vram` 6×,
  `evict_all_vram` 3×, pause/resume, pull/delete de modelos, embeddings (`QueuedOllamaEmbeddings`, `QueuedChromaEmbeddingFunction`).
- Alguns acessam internos (`_lock`, `_history`, `_active_task`, `_heap`, `_paused`) → o shim precisa expor equivalentes.

## OpenMetadata
- `core/openmetadata_governance.py` (1599), cliente único `_om_client = OpenMetadataClient()` (linha 651),
  credenciais `admin@open-metadata.org/admin` via env. Servidor 2.0.8 em :8585 (+ OpenSearch :9200).
- Importado por: queue_auth, queue_guardian_agent, staff_agents, db_guardian_agent, governance_agents,
  judge_inspector, backend/governance_router, backend/health_daemon.

## O que roda no Mac (levantado agora)
| Porta | Processo | launchd |
|---|---|---|
| 8051 | Falador (uvicorn) | com.flose.falador |
| 3051 | ponte WhatsApp | com.flose.falador-whatsapp |
| — | auto-heal / watchdog | com.flose.falador-autoheal / -watchdog |
| 8091 | obsidian-flask | com.flose.obsidian-flask |
| 8000 (**\*:8000, aberto na rede**) | macmini-status (monitor de processos) | — |
| 11434 | Ollama | com.ollama.ollama |
| 8585/8586 | OpenMetadata | — |
| 9200 | OpenSearch | — |
| 5432 | Postgres | — |
