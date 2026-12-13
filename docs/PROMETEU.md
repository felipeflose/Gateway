# 🔥 Prometeu — Portador do Fogo dos Modelos Locais

- **Parceiro N2:** **🧠 Métis** *(Titânide da Prudência e Calibração)*
- **Prioridade na fila de IA:** `P4` (`category="prometeu"`) · **Módulo:** `gateway/prometeu.py`

## Contexto Histórico (para o Panteão e Animação)
**Prometeu** (*"aquele que pensa antes"*) foi o titã visionário que roubou o fogo do Olimpo para dar poder técnico à humanidade. No Gateway, ele mede a chama cognitiva de cada modelo local nos 16 GB de RAM — e quando um modelo falha demais, recorre a **🧠 Métis**, a titânide da sabedoria estratégica (mãe de Atena), para recalibrar a escada de modelos e os prompts.
- **Cena sugerida (animação):** tocha flamejante vermelha (`#ef4444`) alimentando cristais `3B / 7B / 14B` numa balança de precisão sob a constelação pensante de Métis.

## Autonomia & Delegação
- **Autocura:** mede performance real de 7 dias (`ai_tasks`), identifica modelos abaixo de 50% de acerto (com amostra ≥ 5) e reforça o perfil em `sdlc_perfil`.
- **Delegação → 🧠 Métis:** modelos persistindo abaixo de 50% de sucesso ou necessidade de recalibrar `sdlc_laco.NIVEIS` e tetos de contexto.
- **LLM local (P4):** análise estratégica do ranking de modelos (`POST /v1/admin/panteao/prometeu/diagnosticar`).
- **Métricas:** `prometeu_solucao_pct`, `prometeu_delegacao_n2_pct`, `prometeu_solucao_n2_pct`.
