# 🏺 Héstia — Guardiã da Chama, do SSD, do PostgreSQL e dos Backups

- **Parceiro N2:** **⚒️ Hefesto** *(Ferreiro das Fundações e Armazenamento)*
- **Prioridade na fila de IA:** `P3` (`category="hestia"`) · **Módulo:** `gateway/hestia.py`

## Contexto Histórico (para o Panteão e Animação)
Na mitologia grega, **Héstia** é a deusa do lar, da lareira sagrada e da estabilidade doméstica — a primeira a receber oferendas em cada casa porque, sem a chama acesa, nada se sustenta. Quando as fundações físicas (o SSD, as tabelas do PostgreSQL ou os backups) precisam ser reforjadas, ela invoca **⚒️ Hefesto**, o ferreiro divino do fogo e das estruturas sólidas.
- **Cena sugerida (animação):** pira de bronze com chama âmbar (`#f59e0b`) cercada por ânforas do SSD e do PostgreSQL; faíscas da bigorna de Hefesto acendem quando há delegação estrutural.

## Autonomia & Delegação
- **Autocura:** quando o SSD cai abaixo de `20 GB`, aciona limpeza preventiva segura (`disco.garantir_espaco`) antes que downloads de modelos travem.
- **Delegação → ⚒️ Hefesto:** se o SSD segue abaixo de `15 GB`, se o PostgreSQL passa de `4 GB`, ou se o backup diário no Google Drive falhou.
- **LLM local (P3):** diagnóstico sob demanda de crescimento de disco e bancos (`POST /v1/admin/panteao/hestia/diagnosticar`).
- **Métricas:** `hestia_solucao_pct`, `hestia_delegacao_n2_pct`, `hestia_solucao_n2_pct`.
