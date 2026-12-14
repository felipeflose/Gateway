# 👁️ Argos ↔ 🏹 Ártemis — Guardião das Aplicações

- **Menu:** ao lado de **Apps** (`#argos`).
- **Módulo:** [argos.py](../gateway/argos.py).
- **Mitologia:** *Argos Panoptes* tinha cem olhos que jamais fechavam todos ao mesmo tempo; quando uma app cai repetidamente e exige rastreamento estrutural, ele chama **🏹 Ártemis** (N2).
- **4 SLOs:** Disponibilidade das Apps (`= 100%`), Apps Ativas Paradas (`= 0`), Processos Saudáveis (`>= 90%`), Apps Bloqueadas (`= 0`).
- **Autocura → Delegação:** tenta religar com segurança quando `ARGOS_AUTORESTART=1`; se continuar parada ou falhar, delega para **🏹 Ártemis** em `atlas_delegacoes` (`origem='argos'`).
