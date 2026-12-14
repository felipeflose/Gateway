# ⚖️ Nêmesis ↔ 🔮 Dike — Guardiã da Auditoria e Conformidade

- **Menu:** ao lado de **Auditoria** (`#nemesis`).
- **Módulo:** [nemesis.py](../gateway/nemesis.py).
- **Mitologia:** *Nêmesis* protege o equilíbrio e a medida justa dos registros de auditoria; quando uma anomalia de segurança ou taxa crítica de erros rompe o equilíbrio, **🔮 Dike** (Deusa da Justiça Moral) assume em N2.
- **4 SLOs:** Taxa de Erro 24h (`<= 5%`), Acessos Negados 24h (`<= 10`), Latência Média Audit (`<= 2000 ms`), Retenção Limpa `> 30d` (`= 0`).
- **Autocura → Delegação:** expurga automaticamente registros expirados (`audit.purge_old()`); só delega para **🔮 Dike** (`origem='nemesis'`) quando acessos negados `> 25` ou taxa de erro `> 15%` (com ≥ 20 eventos).
