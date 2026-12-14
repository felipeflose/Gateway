# ⚔️ Arsenal do Olimpo — As LLMs como Armas (Classificação por Parâmetros)

> Implementado em [arsenal.py](../gateway/arsenal.py) e governado dinamicamente pelo **🔥 Prometeu** ([prometeu.py](../gateway/prometeu.py)) via endpoint `GET /v1/arsenal`.

## Tabela de Classes de Armas

| Arma | Classe (`arsenal.py`) | Parâmetros / Função | RAM (16 GB) | Velocidade | Quando usar no ecossistema |
|---|---|---|---:|---|---|
| **🗡️ Adaga Relâmpago** | `adaga_relampago` | `≤ 0.5B` (`135m`–`0.5b`) | ~0.4 GB | `< 2s` | Triagem em massa, tags rápidas, classificação simples |
| **🏹 Arco Curto de Bronze** | `arco_bronze` | `1B – 3B` (`1.3b`–`3b`) | ~1.8 GB | `10–35s` | Edições cirúrgicas nível 1, reserva tática sob pressão de RAM |
| **⚔️ Espada de Aço Celeste** | `espada_celeste` | `7B – 9B` | ~4.4–5.6 GB | `25–75s` | **Arma Titular nos 16 GB:** código confiável, JSON estrito e diagnóstico sem swap |
| **🔮 Lança-Espelho de Visão** | `lanca_espelho` | Visão `3B–7B` (`vl`) | ~5.6 GB | `30–120s` | Análise de frames/imagens (Investigador); exige `num_ctx` moderado |
| **🔨 Martelo Colossal de Titã** | `martelo_tita` | `14B` (`phi4:14b`, `coder:14b`) | ~8.4–9.2 GB | `90–300s` | Tarefas pesadas nível 3 — só com RAM livre e swap baixo, senão dá `timed out` |
| **🌋 Catapulta Proibida do Tártaro** | `catapulta_tartaro` | `≥ 30B` (`32b`, `70b`, `72b`) | `> 18 GB` | Inviável | Barrada automaticamente em `ai_queue.DISALLOWED_HEAVY_MODELS` |
| **🧭 Bússola Rúnica** | `bussola_runica` | Embeddings (`nomic-embed-text`) | ~0.3 GB | `< 1s` | Vetorização semântica, busca em notas e catálogo |
| **🐚 Trombeta de Eco** | `trombeta_eco` | Áudio (`whisper-large-v3-turbo`) | ~1.5 GB | `4–15s` | Transcrição de áudio de vídeos |
| **⚡ Raio do Olimpo (N2)** | `raio_olimpo_n2` | Intervenção Divina N2 | Nuvem | Diário 08:00 | Problemas arquiteturais ou correções que armas locais não venceram |

## Regra de Seleção Dinâmica (🔥 Prometeu)
1. Calcula o `score_16gb` de cada arma instalada: `taxa_ok_7d + bônus_família − (timeouts_24h × 12) − penalidade_latência`.
2. Arma com **≥ 3 timeouts em 24h** ou **taxa 7d < 50%** entra em **quarentena** automática.
3. A melhor arma fora de quarentena vira **Titular** em `kv["prometeu_escolha"]` e passa a ser empunhada por Atlas, Odisseu, Semideuses, Olimpo e todos os Guardiões via `atlas.modelo_preferido()`.
