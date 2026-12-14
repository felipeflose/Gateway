# 👑 Olimpo — Agente Master Orquestrador (Gateway + OpenBot)

- **Menu:** ao lado de **Visão geral** (`#olimpo`).
- **Módulos:** [olimpo.py](../gateway/olimpo.py) · [olimpo_painel.py](../gateway/olimpo_painel.py).
- **Workspace OpenBot:** `/Users/felipeflose/OpenBot/Agents/olimpo-master/` (`AGENTS.md`, `olimpo_cli.py`, `.agents/skills/olimpo-master/SKILL.md`).
- **O que faz:**
  1. Consolida todo o ecossistema ao vivo (`GET /v1/olimpo/status`): 10 Guardiões, 5 Semideuses, 6 SLOs da Fila de IA, RAM/Swap, DORA, Arsenal de Armas e delegações N2 pendentes.
  2. Entende pedidos em linguagem natural (`POST /v1/admin/olimpo/comando`) via classificador rápido + LLM local pela fila (P1) e **aciona/delega automaticamente para o Guardião, Semideus ou fila N2 correto**.
  3. Persiste o histórico em `olimpo_conversas` (PostgreSQL, com FK para `modelos`).
