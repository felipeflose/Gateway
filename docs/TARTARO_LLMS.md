# 🌋 Tártaro — Dossiê Completo de Erros e Comportamento das LLMs

> Atualizado automaticamente a partir de `tartaro_erros`, `tartaro_modelos` e `ai_tasks`.

- **Erros catalogados no Tártaro:** 2435 registros (9420 ocorrências totais)
- **Modelos banidos no Tártaro:** 9

## Modelos Banidos (ex-Quarentena)
- **`nvidia/moonshotai/kimi-k3.1-pro`** — motivo: Taxa 7d em 0.0% (0 ok / 13 falhas) (falhas 24h=13, timeouts 24h=8, ok 7d=0.0%)
- **`nvidia/z-ai/glm-5.3-flash`** — motivo: Taxa 7d em 31.2% (5 ok / 11 falhas) (falhas 24h=11, timeouts 24h=6, ok 7d=31.2%)
- **`gemma4:e4b`** — motivo: Taxa 7d em 16.7% (1 ok / 5 falhas) (falhas 24h=0, timeouts 24h=0, ok 7d=16.7%)
- **`qwen2.5-coder:3b`** — motivo: Taxa 7d em 47.6% (40 ok / 44 falhas) (falhas 24h=4, timeouts 24h=0, ok 7d=47.6%)
- **`qwen2.5vl:7b`** — motivo: Taxa 7d em 10.2% (19 ok / 167 falhas) (falhas 24h=84, timeouts 24h=0, ok 7d=10.2%)
- **`qwen2.5vl:3b`** — motivo: Taxa 7d em 25.9% (82 ok / 235 falhas) (falhas 24h=167, timeouts 24h=0, ok 7d=25.9%)
- **`qwen2.5-coder:14b`** — motivo: 3 timeouts em 24h (ok=66.5%, lat=93.4s) (falhas 24h=154, timeouts 24h=3, ok 7d=66.5%)
- **`phi4:14b`** — motivo: 3 timeouts em 24h (ok=75.5%, lat=66.6s) (falhas 24h=27, timeouts 24h=3, ok 7d=75.5%)
- **`qwen2.5-coder:7b`** — motivo: 4 timeouts em 24h (ok=84.8%, lat=29.9s) (falhas 24h=4, timeouts 24h=4, ok 7d=84.8%)

## Mapa das LLMs e O Que Elas Erram (30d)

| Modelo | Chamadas | Acerto | Erros Tártaro | Principais Falhas | Recomendação |
|---|---|---|---|---|---|
| `phi4:14b` | 3653 | 83.6% | 957 | contexto_estouro (230), ram_oom (227), ssd_disco (169) | Prompt excedeu o teto de GPU; resuma entrada e limite num_ctx ao teto seguro. |
| `qwen2.5-coder:14b` | 1293 | 71.2% | 408 | contexto_estouro (284), timeout (44), codigo_teste (30) | Prompt excedeu o teto de GPU; resuma entrada e limite num_ctx ao teto seguro. |
| `qwen2.5vl:3b` | 464 | 44.1% | 251 | ssd_disco (174), modelo_incompativel_400 (63), ram_oom (8) | Não dispare download de modelo novo sem >= 15 GB livres; use armas já instaladas. |
| `qwen2.5vl:7b` | 702 | 71.3% | 198 | ssd_disco (150), ram_oom (22), modelo_incompativel_400 (18) | Não dispare download de modelo novo sem >= 15 GB livres; use armas já instaladas. |
| `qwen2.5-coder:7b` | 1598 | 94.3% | 218 | codigo_teste (85), ssd_disco (56), timeout (29) | Falha de código/teste (pytest/lint); gere card cirúrgico de 1–3 arquivos. |
| `qwen2.5-coder:3b` | 471 | 86.7% | 62 | ssd_disco (55), desconhecido (5), timeout (1) | Não dispare download de modelo novo sem >= 15 GB livres; use armas já instaladas. |
| `nvidia/moonshotai/kimi-k3.1-pro` | 15 | 0.0% | 15 | timeout (10), rede_http (5) | Reduza num_ctx (<=4096 em 14B) ou troque para arma 7B/3B; evite rodar sob swap. |
| `nvidia/z-ai/glm-5.3-flash` | 16 | 31.2% | 13 | timeout (8), desconhecido (5) | Reduza num_ctx (<=4096 em 14B) ou troque para arma 7B/3B; evite rodar sob swap. |
| `gemma4:e4b` | 26 | 16.7% | 5 | timeout (5) | Reduza num_ctx (<=4096 em 14B) ou troque para arma 7B/3B; evite rodar sob swap. |
| `qwen2.5-coder:1.5b` | 2788 | 90.3% | 1341 | rede_http (919), gateway_reinicio (393), ssd_disco (21) | Falha transitória de rede/HTTP; tente em N1 antes de delegar. |
| `qwen2.5:3b` | 2673 | 93.3% | 1076 | rede_http (1035), ssd_disco (31), ram_oom (6) | Falha transitória de rede/HTTP; tente em N1 antes de delegar. |
| `gemma2:9b` | 1649 | 93.8% | 102 | ram_oom (25), ssd_disco (24), download_modelo (23) | Ejete modelos ociosos e prefira 3B–7B quando RAM livre < 4.5 GB ou houver reserva. |
| `bonsai-2:2b` | 76 | 28.9% | 54 | modelo_incompativel_400 (50), download_modelo (4) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `deepseek-coder:1.3b` | 31141 | 99.9% | 43 | download_modelo (22), gateway_reinicio (17), timeout (2) | Download/manifest falhou no Ollama; escolha alternativa já instalada no Mac. |
| `qwen2.5:1.5b` | 0 | 0.0% | 63 | rede_http (63) | Falha transitória de rede/HTTP; tente em N1 antes de delegar. |
| `llama3:8b` | 104 | 61.4% | 27 | timeout (15), ssd_disco (7), gateway_reinicio (5) | Reduza num_ctx (<=4096 em 14B) ou troque para arma 7B/3B; evite rodar sob swap. |
| `phonon:latest` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `d1-omni:600m` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `laya:latest` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `tev1:0.8b` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |

## Cadeia Oficial de Escalonamento
- **N1 (Local / Fila IA)** -> **N2 (`agy`)** -> **N3 (`claude-code`, exclusivo do N2 `agy`)**.
