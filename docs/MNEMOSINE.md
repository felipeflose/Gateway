# 📜 Mnemosine ↔ 📚 Clio — Guardiã do Catálogo e Metadados

- **Menu:** ao lado de **Catálogo** (`#mnemosine`).
- **Módulo:** [mnemosine.py](../gateway/mnemosine.py).
- **Mitologia:** *Mnemosine*, Titânide da Memória e mãe das Musas, guarda a memória estrutural do ecossistema (OpenMetadata + FKs no PostgreSQL) e recorre à sua filha **📚 Clio** (Musa da História) quando a linhagem precisa de reparo N2.
- **4 SLOs:** OpenMetadata Online (`= 100%`), Cobertura do Catálogo (`= 100%`), Pendentes de Sync (`= 0`), Integridade FKs PG (`= 100%`).
- **Autocura → Delegação:** re-sincroniza automaticamente apps dessincronizadas via `catalog.sync_app()` quando o OpenMetadata está online; só delega para **📚 Clio** (`origem='mnemosine'`) se o OpenMetadata estiver offline ou o sync falhar.
