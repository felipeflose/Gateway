# 🌿 Deméter ↔ 🌾 Perséfone — Guardiã dos Bancos de Dados PostgreSQL 16

## Contexto Histórico & Mitológico
- **🌿 Deméter (N1 — Local 24/7):** Deusa grega da colheita, dos celeiros sagrados e da ordem da terra fértil. No Gateway, ela fica ao lado da aba **🗄️ Bancos**, vigiando todos os bancos PostgreSQL 16 do Mac (`gateway_db`, `falador_db`, `investigador_db`, `obsidian_graph_db`, `pilulas_db`, `openmetadata_db`), medindo a nota `%` de saúde de cada banco, garantindo chaves primárias, chaves estrangeiras (FKs), diagramas ER (Graphviz) e backups diários conferidos no Google Drive.
- **🌾 Perséfone (N2 — Conselho Offline 08:00):** Filha de Deméter e Rainha das Profundezas e da Renovação. Quando surgem tabelas sem chave primária, colunas apontando para outras tabelas sem FK com registros órfãos ou falhas de backup que exigem migração/correção estrutural profunda, Deméter delega à **🌾 Perséfone**.
- **Cena para a Grande Animação:** Celeiro verde-esmeralda com silos de dados PostgreSQL interligados por raízes luminosas (FKs); a coroa de grãos de Perséfone brilha no subsolo quando há delegação estrutural.

## Validação `%` de Cada Banco (`gateway/demeter.py`)
Cada banco é avaliado ao vivo por critérios concretos:
1. Sem erro de auditoria (acessível no PostgreSQL 16).
2. `0` tabelas sem chave primária (`PRIMARY KEY`).
3. `0` colunas sem `FOREIGN KEY` apontando para outra tabela (e contagem exata de órfãos via `gateway/dba.py`).
4. Diagrama ER em SVG gerado (`docs/diagramas/<banco>.svg`).
5. Backup diário (03:30) no Google Drive conferido com `pg_restore --list` (`gateway/backup.py`).

## Metas (SLOs) de 🌿 Deméter
- **Saúde dos Bancos:** `>= 80%` (crítico `< 50%`)
- **Tabelas sem PK:** `= 0`
- **Colunas sem FK / Órfãos:** `= 0`
- **Backups Conferidos (Drive):** `= 100%` (crítico `< 70%` ou > 48h)

## Autocura N1 vs. Delegação N2
- **Autocura N1:** se a auditoria DBA estiver ausente/vencida (>24h), dispara `dba.rodar()`; se algum banco interno com tabelas estiver sem diagrama SVG, gera `dba.diagrama(banco)`.
- **Delegação N2 (`🌾 Perséfone`):** tabelas sem PK, colunas sem FK com órfãos ou backup diário não conferido.

## Endpoints
- `GET /v1/bancos/resumo` / `GET /v1/admin/bancos/resumo` — saúde `%`, tamanho MB, tabelas, FKs, órfãos e backup de todos os bancos.
- `POST /v1/admin/bancos/auditar-todos` — roda auditoria estrutural em todos os bancos.
- `POST /v1/admin/bancos/{banco}/auditar` · `POST /v1/admin/bancos/{banco}/diagrama` · `GET /v1/admin/bancos/{banco}/diagrama.svg`.
- `GET /v1/admin/backup` · `POST /v1/admin/backup`.
- `GET /v1/panteao/demeter` · `POST /v1/admin/panteao/demeter/rodar` · `/diagnosticar`.
