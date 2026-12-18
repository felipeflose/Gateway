# 🌋 Tártaro — Dossiê Completo de Erros e Comportamento das LLMs

> Atualizado automaticamente a partir de `tartaro_erros`, `tartaro_modelos` e `ai_tasks`.

- **Erros catalogados no Tártaro:** 1467 registros (5127 ocorrências totais)
- **Modelos banidos no Tártaro:** 4

## Modelos Banidos (ex-Quarentena)
- **`gemma4:e4b`** — motivo: Taxa 7d em 16.7% (1 ok / 5 falhas) (falhas 24h=0, timeouts 24h=0, ok 7d=16.7%)
- **`qwen2.5vl:7b`** — motivo: Taxa 7d em 30.8% (37 ok / 83 falhas) (falhas 24h=66, timeouts 24h=0, ok 7d=30.8%)
- **`qwen2.5-coder:7b`** — motivo: 4 timeouts em 24h (ok=84.8%, lat=29.9s) (falhas 24h=4, timeouts 24h=4, ok 7d=84.8%)
- **`qwen2.5vl:3b`** — motivo: Taxa 7d em 49.0% (24 ok / 25 falhas) (falhas 24h=25, timeouts 24h=0, ok 7d=49.0%)

## Mapa das LLMs e O Que Elas Erram (30d)

| Modelo | Chamadas | Acerto | Erros Tártaro | Principais Falhas | Recomendação |
|---|---|---|---|---|---|
| `qwen2.5-coder:7b` | 1135 | 92.3% | 193 | codigo_teste (84), ssd_disco (51), timeout (21) | Falha de código/teste (pytest/lint); gere card cirúrgico de 1–3 arquivos. |
| `qwen2.5vl:7b` | 614 | 81.4% | 111 | ssd_disco (64), ram_oom (22), modelo_incompativel_400 (17) | Não dispare download de modelo novo sem >= 15 GB livres; use armas já instaladas. |
| `qwen2.5vl:3b` | 286 | 70.9% | 80 | modelo_incompativel_400 (60), ram_oom (8), ssd_disco (6) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `gemma4:e4b` | 26 | 16.7% | 5 | timeout (5) | Reduza num_ctx (<=4096 em 14B) ou troque para arma 7B/3B; evite rodar sob swap. |
| `phi4:14b` | 3453 | 83.5% | 653 | ram_oom (227), ssd_disco (169), contexto_estouro (116) | Ejete modelos ociosos e prefira 3B–7B quando RAM livre < 4.5 GB ou houver reserva. |
| `qwen2.5:3b` | 2606 | 96.0% | 1035 | rede_http (1012), ssd_disco (13), ram_oom (6) | Falha transitória de rede/HTTP; tente em N1 antes de delegar. |
| `qwen2.5-coder:1.5b` | 1706 | 90.0% | 852 | rede_http (445), gateway_reinicio (392), ssd_disco (7) | Falha transitória de rede/HTTP; tente em N1 antes de delegar. |
| `qwen2.5-coder:14b` | 814 | 74.3% | 223 | contexto_estouro (116), timeout (41), codigo_teste (27) | Prompt excedeu o teto de GPU; resuma entrada e limite num_ctx ao teto seguro. |
| `gemma2:9b` | 1647 | 93.9% | 100 | ram_oom (25), download_modelo (23), ssd_disco (22) | Ejete modelos ociosos e prefira 3B–7B quando RAM livre < 4.5 GB ou houver reserva. |
| `qwen2.5-coder:3b` | 467 | 87.4% | 57 | ssd_disco (50), desconhecido (5), timeout (1) | Não dispare download de modelo novo sem >= 15 GB livres; use armas já instaladas. |
| `bonsai-2:2b` | 76 | 28.9% | 54 | modelo_incompativel_400 (50), download_modelo (4) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `deepseek-coder:1.3b` | 31141 | 99.9% | 43 | download_modelo (22), gateway_reinicio (17), ram_oom (2) | Download/manifest falhou no Ollama; escolha alternativa já instalada no Mac. |
| `llama3:8b` | 104 | 61.4% | 27 | timeout (15), ssd_disco (7), gateway_reinicio (5) | Reduza num_ctx (<=4096 em 14B) ou troque para arma 7B/3B; evite rodar sob swap. |
| `d1-omni:600m` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `tev1:0.8b` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `laya:latest` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `phonon:latest` | 12 | 0.0% | 12 | modelo_incompativel_400 (12) | Modelo não suporta chat/API (ex.: TTS/áudio/embed); nunca roteie como chat. |
| `nomic-embed-text:latest` | 91471 | 100.0% | 10 | gateway_reinicio (7), download_modelo (2), timeout (1) | Tarefa interrompida por reinício do Gateway; reavalie antes de escalar ao N2. |
| `qwen2.5:1.5b` | 0 | 0.0% | 18 | rede_http (18) | Falha transitória de rede/HTTP; tente em N1 antes de delegar. |
| `exaone3.5:2.4b` | 8 | 0.0% | 8 | download_modelo (8) | Download/manifest falhou no Ollama; escolha alternativa já instalada no Mac. |

## Cadeia Oficial de Escalonamento
- **N1 (Local / Fila IA)** -> **N2 (`agy`)** -> **N3 (`claude-code`, exclusivo do N2 `agy`)**.
