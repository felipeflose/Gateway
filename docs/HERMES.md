# ⚡ Hermes — Mensageiro das Apps, WhatsApp e Webhooks

- **Parceiro N2:** **☀️ Apolo** *(Deus da Clareza e Restauração do Sinal)*
- **Prioridade na fila de IA:** `P3` (`category="hermes"`) · **Módulo:** `gateway/hermes.py`

## Contexto Histórico (para o Panteão e Animação)
Filho de Zeus e Maia, **Hermes** de sandálias aladas cruzava fronteiras entre deuses e mortais garantindo que nenhuma mensagem se perdesse. Irmão olímpico de **☀️ Apolo** (com quem trocou a lira pelo caduceu), Hermes corre com a fila do WhatsApp e os webhooks; quando um canal perde a sintonia, chama Apolo para trazer luz e restaurar a comunicação.
- **Cena sugerida (animação):** caduceu ciano (`#06b6d4`) com asas pulsando entre nós (WhatsApp, Webhooks, Falador 8051); halo solar de Apolo ilumina conexões restauradas.

## Autonomia & Delegação
- **Autocura:** destrava mensagens pendentes atrasadas em `wa_outbox` (`next_at` vencido há > 5 min) e monitora o pulso dos processos das apps registradas.
- **Delegação → ☀️ Apolo:** mensagens mortas (`status='morto'`) na fila do WhatsApp ou webhooks com falha definitiva em `webhook_queue`.
- **LLM local (P3):** diagnóstico de gargalos nos canais (`POST /v1/admin/panteao/hermes/diagnosticar`).
- **Métricas:** `hermes_solucao_pct`, `hermes_delegacao_n2_pct`, `hermes_solucao_n2_pct`.
