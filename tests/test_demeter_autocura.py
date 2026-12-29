"""Testes de autocura de delegações na Deméter quando o banco PostgreSQL é regularizado."""
from __future__ import annotations

import time

from gateway import atlas, db, demeter


def test_demeter_fecha_delegacoes_quando_banco_fica_limpo():
    d_pk = atlas.criar_delegacao(
        alvo="demeter:falador_db:sem_pk",
        titulo="[Deméter] falador_db: 1 tabela(s) sem chave primária",
        acao_pedida="Regularizar PK",
        origem="demeter",
    )
    d_fk = atlas.criar_delegacao(
        alvo="demeter:falador_db:orfaos_fk",
        titulo="[Deméter] falador_db: 1 coluna sem FK",
        acao_pedida="Regularizar FK",
        origem="demeter",
    )
    d_bk = atlas.criar_delegacao(
        alvo="demeter:falador_db:backup_falho",
        titulo="[Deméter] Backup diário de falador_db falhou",
        acao_pedida="Conferir backup",
        origem="demeter",
    )

    saude_limpa = {
        "timestamp": time.time(),
        "postgres_ativo": True,
        "total_bancos": 1,
        "total_mb": 100.0,
        "total_tabelas": 80,
        "total_ligacoes": 53,
        "tabelas_sem_pk": 0,
        "colunas_sem_fk": 0,
        "orfaos_total": 0,
        "score_bancos_pct": 100.0,
        "auditoria_em": time.time(),
        "auditoria_idade_h": 0.1,
        "novos_problemas": [],
        "backup": {"ok": True, "em": time.time(), "idade_h": 1.0, "conferidos": 1, "total": 1, "conferido_pct": 100.0},
        "bancos": [{
            "banco": "falador_db",
            "externo": False,
            "mb": 100.0,
            "conexoes": 1,
            "cache_hit_pct": 99.0,
            "tabelas": 80,
            "ligacoes": 53,
            "sem_chave_primaria": [],
            "sem_ligacao": [],
            "orfaos_total": 0,
            "erro": None,
            "tem_diagrama_svg": True,
            "backup": {"conferido": True, "bytes": 1048576},
        }],
    }

    res = demeter.rodar_ciclo(saude_override=saude_limpa)
    assert res["ok"] is True

    for d in (d_pk, d_fk, d_bk):
        row = db.one("SELECT status, resolucao FROM atlas_delegacoes WHERE delegacao_id=?", (d["delegacao_id"],))
        assert row and row["status"] == "concluida"
        assert "Autocura Deméter" in (row["resolucao"] or "")
