# 🌋 Tártaro — Dossiê Completo de Erros e Comportamento das LLMs

> Atualizado automaticamente a partir de `tartaro_erros`, `tartaro_modelos` e `ai_tasks`.

- **Erros catalogados no Tártaro:** 2984 registros (11879 ocorrências totais)
- **Modelos banidos no Tártaro:** 6

## Modelos Banidos (ex-Quarentena)
- **`gemma4:e4b`** — motivo: Taxa 7d em 16.7% (1 ok / 5 falhas) (falhas 24h=0, timeouts 24h=0, ok 7d=16.7%)
- **`nvidia/moonshotai/kimi-k3.1-pro`** — motivo: Taxa 7d em 0.0% (0 ok / 48 falhas) (falhas 24h=35, timeouts 24h=3, ok 7d=0.0%)
- **`nvidia/z-ai/glm-5.3-flash`** — motivo: Taxa 7d em 28.1% (16 ok / 41 falhas) (falhas 24h=30, timeouts 24h=12, ok 7d=28.1%)
- **`qwen2.5vl:7b`** — motivo: Taxa 7d em 35.5% (11 ok / 188 falhas) (falhas 24h=26, timeouts 24h=0, ok 7d=35.5%)
- **`qwen2.5-coder:14b`** — motivo: 3 timeouts em 24h (ok=62.8%, lat=123.4s) (falhas 24h=65, timeouts 24h=3, ok 7d=62.8%)
- **`phi4:14b`** — motivo: 4 timeouts em 24h (ok=92.7%, lat=70.1s) (falhas 24h=4, timeouts 24h=4, ok 7d=92.7%)

## Mapa das LLMs e O Que Elas Erram (30d)

| Modelo | Chamadas | Acerto | Erros Tártaro | Principais Falhas | Recomendação |
|---|---|---|---|---|---|
| `phi4:14b` | 3694 | 83.7% | 961 | contexto_estouro (230), ram_oom (227), ssd_disco (169) | Prompt excedeu o teto de GPU; resuma entrada e limite num_ctx ao teto seguro. |
| `qwen2.5-coder:14b` | 1411 | 69.0% | 475 | contexto_estouro (340), timeout (47), codigo_teste (30) | Prompt excedeu o teto de GPU; resuma entrada e limite num_ctx ao teto seguro. |
| `qwen2.5vl:7b` | 727 | 69.0% | 222 | ssd_disco (173), ram_oom (22), modelo_incompativel_400 (18) | Não dispare download de modelo novo sem >= 15 GB livres; use armas já instaladas. |
| `nvidia/moonshotai/kimi-k3.1-pro` | 48 | 0.0% | 50 | desconhecido (31), timeout (13), rede_http (6) | Inspecione erro_bruto completo no Tártaro antes de repetir a chamada. |
| `nvidia/z-ai/glm-5.3-flash` | 57 | 28.1% | 43 | desconhecido (23), timeout (20) | Inspecione erro_bruto completo no Tártaro antes de repetir a chamada. |
| `gemma4:e4b` | 26 | 16.7% | 5 | timeout (5) | Reduza num_ctx (<=4096 em 14B) ou troque para arma 7B/3B; evite rodar sob swap. |
| `qwen2.5-coder:1.5b` | 2888 | 90.4% | 1391 | rede_http (968), gateway_reinicio (393), ssd_disco (21) | Falha transitória de rede/HTTP; tente em N1 antes de delegar. |
| `qwen2.5:3b` | 2693 | 90.7% | 1093 | rede_http (1035), ssd_disco (48), ram_oom (6) | Falha transitória de rede/HTTP; tente em N1 antes de delegar. |
| `qwen2.5vl:3b` | 517 | 40.2% | 295 | ssd_disco (217), modelo_incompativel_400 (63), ram_oom (8) | Não dispare download de modelo novo sem >= 15 GB livres; use armas já instaladas. |
| `qwen2.5-coder:7b` | 1837 | 95.1% | 222 | codigo_teste (85), ssd_disco (56), timeout (29) | Falha de código/teste (pytest/lint); gere card cirúrgico de 1–3 arquivos. |
| `gemma2:9b` | 1649 | 93.8% | 102 | ram_oom (25), ssd_disco (24), download_modelo (23) | Ejete modelos ociosos e prefira 3B–7B quando RAM livre < 4.5 GB ou houver reserva. |
| `qwen2.5-coder:3b` | 471 | 86.7% | 63 | ssd_disco (55), desconhecido (6), timeout (1) | Não dispare download de modelo novo sem >= 15 GB livres; use armas já instaladas. |
| `bonsai-2:2b` | 76 | 28.9% | 54 | modelo_incompativel_400 (50), download_modelo (4) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `deepseek-coder:1.3b` | 31141 | 99.9% | 43 | download_modelo (22), gateway_reinicio (17), ram_oom (2) | Download/manifest falhou no Ollama; escolha alternativa já instalada no Mac. |
| `qwen2.5:1.5b` | 0 | 0.0% | 63 | rede_http (63) | Falha transitória de rede/HTTP; tente em N1 antes de delegar. |
| `llama3:8b` | 104 | 61.4% | 27 | timeout (15), ssd_disco (7), gateway_reinicio (5) | Reduza num_ctx (<=4096 em 14B) ou troque para arma 7B/3B; evite rodar sob swap. |
| `d1-omni:600m` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `laya:latest` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `tev1:0.8b` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `phonon:latest` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |

## Cadeia Oficial de Escalonamento
- **N1 (Local / Fila IA)** -> **N2 (`agy`)** -> **N3 (`claude-code`, exclusivo do N2 `agy`)**.
