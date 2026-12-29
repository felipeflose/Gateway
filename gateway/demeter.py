"""Deméter — Deusa dos Celeiros e Guardiã dos Bancos PostgreSQL (parceira N2: 🌾 Perséfone).

Autonomia:
  - Consolida ao vivo todos os bancos PostgreSQL do Mac (`gateway_db`, `falador_db`, `investigador_db`,
    `obsidian_graph_db`, `pilulas_db`, `openmetadata_db`), combinando tamanho em MB, conexões ativas,
    auditoria estrutural (`gateway/dba.py`: tabelas, FKs, sem PK, colunas sem FK + órfãos),
    existência de diagramas ER (`.svg`/`.png`) e status do backup diário no Google Drive (`gateway/backup.py`).
  - Calcula nota percentual real (`0–100%`) por banco e global (`score_bancos_pct`).
  - Autocura N1: dispara auditoria `dba.rodar()` quando vencida (>24h) ou ausente, e regenera diagramas
    ER faltantes (`dba.diagrama(banco)`).
  - Só delega para 🌾 Perséfone (N2 — Rainha das Profundezas) quando há tabelas sem chave primária,
    colunas sem FK com órfãos ou backup diário falho/vencido que exigem correção estrutural.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable
from typing import Any

from . import ambiente, atlas, backup, db, dba, panteao

log = logging.getLogger("gateway.demeter")

AGENTE = "demeter"
INTERVALO_PADRAO = int(os.environ.get("DEMETER_INTERVALO", "1800"))  # 30 min

_lock = threading.Lock()
_worker: threading.Thread | None = None
_pg_cache: dict[str, Any] = {"ts": 0.0, "data": {}}


def _metricas_pg_ao_vivo(max_age_s: float = 30.0) -> dict[str, dict[str, Any]]:
    """Consulta tamanho em MB e conexões ativas de cada banco no PostgreSQL (cache 30s)."""
    if (time.time() - _pg_cache["ts"]) < max_age_s and _pg_cache["data"]:
        return dict(_pg_cache["data"])
    dados: dict[str, dict[str, Any]] = {}
    if not db.usando_postgres():
        return dados
    try:
        rows = db.query(
            "SELECT d.datname, "
            "ROUND(pg_database_size(d.datname)/1048576.0, 2) AS mb, "
            "COALESCE(s.numbackends, 0) AS conexoes, "
            "COALESCE(ROUND(100.0 * s.blks_hit / NULLIF(s.blks_hit + s.blks_read, 0), 1), 100.0) AS cache_hit_pct "
            "FROM pg_database d "
            "LEFT JOIN pg_stat_database s ON s.datname = d.datname "
            "WHERE NOT d.datistemplate AND d.datname <> 'postgres' "
            "ORDER BY d.datname"
        )
        for r in rows:
            nome = str(r["datname"])
            if (nome in ambiente.copias(os.environ) or nome.endswith("_test")
                    or nome.startswith(("ensaio_", "dba_teste_", "restauro_"))):
                continue
            dados[nome] = {
                "mb": float(r["mb"] or 0.0),
                "conexoes": int(r["conexoes"] or 0),
                "cache_hit_pct": float(r["cache_hit_pct"] if r.get("cache_hit_pct") is not None else 100.0),
            }
    except Exception as e:
        log.debug("Deméter: erro lendo pg_database: %s", e)
    _pg_cache.update(ts=time.time(), data=dados)
    return dict(dados)


def _score_banco(item: dict[str, Any]) -> tuple[float, list[dict[str, Any]]]:
    """Calcula a nota % objetiva de um banco PostgreSQL com base em critérios concretos."""
    checks: list[dict[str, Any]] = []
    checks.append({
        "nome": "Sem erro de auditoria",
        "ok": not bool(item.get("erro")),
        "detalhe": item.get("erro") or "acessível",
    })
    if not item.get("externo"):
        sem_pk = len(item.get("sem_chave_primaria") or [])
        checks.append({
            "nome": "Todas as tabelas com chave primária",
            "ok": sem_pk == 0,
            "detalhe": "0 sem PK" if sem_pk == 0 else f"{sem_pk} sem PK",
        })
        orfaos = sum(int(x.get("orfaos") or 0) for x in (item.get("sem_ligacao") or []))
        sem_fk = len(item.get("sem_ligacao") or [])
        checks.append({
            "nome": "Sem colunas órfãs / sem FK",
            "ok": sem_fk == 0,
            "detalhe": "integridade total" if sem_fk == 0 else f"{sem_fk} coluna(s) · {orfaos} órfão(s)",
        })
        checks.append({
            "nome": "Diagrama ER (SVG) disponível",
            "ok": bool(item.get("tem_diagrama_svg")),
            "detalhe": "docs/diagramas" if item.get("tem_diagrama_svg") else "não gerado ainda",
        })
    bkp = item.get("backup") or {}
    if bkp:
        checks.append({
            "nome": "Backup diário conferido no Drive",
            "ok": bool(bkp.get("conferido")),
            "detalhe": f"{round((bkp.get('bytes') or 0)/1048576.0, 1)} MB" if bkp.get("conferido") else (bkp.get("erro") or "falhou"),
        })
    ok_n = sum(1 for c in checks if c["ok"])
    score = round(ok_n / max(1, len(checks)) * 100.0, 1)
    return score, checks


def coletar_saude(
    *,
    dba_override: dict[str, Any] | None = None,
    backup_override: dict[str, Any] | None = None,
    pg_override: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Snapshot unificado de todos os bancos PostgreSQL, auditoria estrutural, diagramas e backups."""
    dba_st = dba_override if dba_override is not None else (dba.estado() or {})
    bkp_st = backup_override if backup_override is not None else (backup.estado() or {})
    pg_live = pg_override if pg_override is not None else _metricas_pg_ao_vivo()

    dba_bancos = dba_st.get("bancos") if isinstance(dba_st.get("bancos"), dict) else {}
    bkp_bancos = bkp_st.get("bancos") if isinstance(bkp_st.get("bancos"), dict) else {}

    nomes = sorted(set(pg_live.keys()) | set(dba_bancos.keys()) | set(bkp_bancos.keys()))
    lista: list[dict[str, Any]] = []
    tot_mb = 0.0
    tot_tabelas = 0
    tot_fks = 0
    tot_sem_pk = 0
    tot_sem_fk = 0
    tot_orfaos = 0
    bkp_ok = 0
    bkp_tot = 0

    for nome in nomes:
        if (nome in ambiente.copias(os.environ) or nome.endswith("_test")     # auditoria antiga ainda pode citá-los
                or nome.startswith(("ensaio_", "dba_teste_", "restauro_"))):
            continue
        aud = dba_bancos.get(nome) or {}
        pg = pg_live.get(nome) or {}
        bk = bkp_bancos.get(nome) or {}
        externo = bool(aud.get("externo") or nome in dba.EXTERNOS)
        svg_path = dba.DIAGRAMAS / f"{nome}.svg"
        png_path = dba.DIAGRAMAS / f"{nome}.png"

        sem_pk = list(aud.get("sem_chave_primaria") or [])
        sem_lig = list(aud.get("sem_ligacao") or [])
        orfaos = sum(int(x.get("orfaos") or 0) for x in sem_lig)
        mb = float(pg.get("mb") or 0.0)
        tabelas = int(aud.get("tabelas") or 0)
        ligacoes = int(aud.get("ligacoes") or 0)

        item = {
            "banco": nome,
            "externo": externo,
            "mb": round(mb, 2),
            "conexoes": int(pg.get("conexoes") or 0),
            "cache_hit_pct": float(pg.get("cache_hit_pct", 100.0)),
            "tabelas": tabelas,
            "ligacoes": ligacoes,
            "sem_chave_primaria": sem_pk,
            "sem_ligacao": sem_lig,
            "orfaos_total": orfaos,
            "erro": aud.get("erro"),
            "auditado_em": aud.get("em") or dba_st.get("em"),
            "tem_diagrama_svg": svg_path.is_file(),
            "tem_diagrama_png": png_path.is_file(),
            "diagrama_mtime": svg_path.stat().st_mtime if svg_path.is_file() else None,
            "backup": bk,
        }
        score, checks = _score_banco(item)
        item["score_pct"] = score
        item["checks"] = checks
        item["status"] = "saudavel" if score >= 80.0 else ("atencao" if score >= 50.0 else "critico")
        lista.append(item)

        tot_mb += mb
        tot_tabelas += tabelas
        tot_fks += ligacoes
        if not externo:
            tot_sem_pk += len(sem_pk)
            tot_sem_fk += len(sem_lig)
            tot_orfaos += orfaos
        if bk:
            bkp_tot += 1
            if bk.get("conferido"):
                bkp_ok += 1

    bkp_em = bkp_st.get("em")
    bkp_idade_h = round((time.time() - float(bkp_em)) / 3600.0, 1) if bkp_em else None
    aud_em = dba_st.get("em")
    aud_idade_h = round((time.time() - float(aud_em)) / 3600.0, 1) if aud_em else None
    bkp_pct = round(bkp_ok / bkp_tot * 100.0, 1) if bkp_tot else (100.0 if not db.usando_postgres() else 0.0)
    score_global = round(sum(b["score_pct"] for b in lista) / len(lista), 1) if lista else 100.0

    return {
        "timestamp": time.time(),
        "postgres_ativo": db.usando_postgres(),
        "total_bancos": len(lista),
        "total_mb": round(tot_mb, 1),
        "total_tabelas": tot_tabelas,
        "total_ligacoes": tot_fks,
        "tabelas_sem_pk": tot_sem_pk,
        "colunas_sem_fk": tot_sem_fk,
        "orfaos_total": tot_orfaos,
        "score_bancos_pct": score_global,
        "auditoria_em": aud_em,
        "auditoria_idade_h": aud_idade_h,
        "novos_problemas": list(dba_st.get("novos") or []),
        "backup": {
            "ok": bkp_st.get("ok"),
            "em": bkp_em,
            "idade_h": bkp_idade_h,
            "pasta": bkp_st.get("pasta"),
            "segundos": bkp_st.get("segundos"),
            "erro": bkp_st.get("erro"),
            "conferidos": bkp_ok,
            "total": bkp_tot,
            "conferido_pct": bkp_pct,
        },
        "bancos": lista,
    }


def slos_agente(saude: dict | None = None) -> dict:
    """4 métricas (SLOs) sob responsabilidade de 🌿 Deméter."""
    s = saude or coletar_saude()
    score = float(s.get("score_bancos_pct") or 0.0)
    sem_pk = int(s.get("tabelas_sem_pk") or 0)
    sem_fk = int(s.get("colunas_sem_fk") or 0)
    orfaos = int(s.get("orfaos_total") or 0)
    bkp = s.get("backup") or {}
    bkp_pct = float(bkp.get("conferido_pct") if bkp.get("conferido_pct") is not None else 100.0)
    bkp_idade = bkp.get("idade_h")
    bkp_ok = bkp_pct >= 100.0 and (bkp_idade is None or bkp_idade <= 36.0)
    slos = [
        panteao.slo("bancos_saude_pct", "Saúde dos Bancos", score, "%", ">= 80%",
                    score >= 80.0, critica=(score < 50.0), detalhe=f"{s.get('total_bancos', 0)} bancos · {s.get('total_mb', 0):.0f} MB"),
        panteao.slo("tabelas_sem_pk", "Tabelas sem PK", sem_pk, "", "= 0",
                    sem_pk == 0, critica=(sem_pk > 0), detalhe="todas precisam de chave primária"),
        panteao.slo("colunas_sem_fk", "Colunas sem FK / Órfãos", sem_fk, "", "= 0",
                    sem_fk == 0 and orfaos == 0, critica=(orfaos > 0), detalhe=f"{orfaos} órfão(s) detectado(s)"),
        panteao.slo("backup_conferido_pct", "Backups Conferidos (Drive)", bkp_pct, "%", "= 100%",
                    bkp_ok, critica=(bkp_pct < 70.0 or (bkp_idade is not None and bkp_idade > 48.0)),
                    detalhe=f"{bkp.get('conferidos', 0)}/{bkp.get('total', 0)} conferidos"),
    ]
    return panteao.avaliar_slos(slos)


def rodar_ciclo(
    *,
    saude_override: dict[str, Any] | None = None,
    auditar_fn: Callable[[], dict] | None = None,
    diagrama_fn: Callable[[str], dict] | None = None,
) -> dict:
    """Patrulha de 🌿 Deméter: audita bancos/diagramas em N1 e delega falhas estruturais para 🌾 Perséfone."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "demeter já está em patrulha dos bancos"}
    inicio = time.time()
    try:
        panteao.marcar_passo(AGENTE, "varrendo", "postgres", "Verificando bancos PostgreSQL, FKs, diagramas e backups...")
        s = saude_override if saude_override is not None else coletar_saude()
        acoes: list[dict] = []

        # 1. Autocura N1: se auditoria DBA está ausente ou com > 24h, dispara auditoria completa
        aud_idade = s.get("auditoria_idade_h")
        if (aud_idade is None or aud_idade > 24.0) and (auditar_fn is not None or (saude_override is None and db.usando_postgres())):
            try:
                fn = auditar_fn or dba.rodar
                fn()
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="auditoria_bancos", alvo="postgres:todos", severidade="baixa",
                    detalhe=f"Auditoria DBA estava ausente/vencida ({aud_idade}h)",
                    acao_tomada="Deméter executou auditoria completa dos bancos PostgreSQL",
                    status="autocura",
                ))
                if saude_override is None:
                    s = coletar_saude()
            except Exception as e:
                log.warning("Deméter falha na auditoria DBA: %s", e)

        # 2. Autocura N1: gerar diagrama ER para bancos internos que ainda não possuem SVG
        for b in s.get("bancos") or []:
            if b.get("externo") or b.get("erro") or b.get("tem_diagrama_svg"):
                continue
            if int(b.get("tabelas") or 0) == 0:
                continue
            try:
                fn_d = diagrama_fn or dba.diagrama
                fn_d(b["banco"])
                acoes.append(panteao.registrar_acao(
                    agente=AGENTE, tipo="diagrama_er", alvo=b["banco"], severidade="baixa",
                    detalhe=f"Banco {b['banco']} estava sem diagrama ER SVG",
                    acao_tomada=f"Deméter gerou diagrama docs/diagramas/{b['banco']}.svg",
                    status="autocura",
                ))
            except Exception as e:
                log.debug("Deméter não conseguiu gerar diagrama de %s: %s", b["banco"], e)

        # 3. Delegações N2 para 🌾 Perséfone quando há dívida estrutural real
        for b in s.get("bancos") or []:
            if b.get("externo"):
                continue
            nome = b["banco"]
            sem_pk = b.get("sem_chave_primaria") or []
            sem_fk = b.get("sem_ligacao") or []
            orfaos = int(b.get("orfaos_total") or 0)

            if sem_pk:
                d = atlas.criar_delegacao(
                    alvo=f"demeter:{nome}:sem_pk",
                    titulo=f"[Deméter] {nome}: {len(sem_pk)} tabela(s) sem chave primária",
                    acao_pedida=(
                        f"Banco {nome} possui tabelas sem PRIMARY KEY: {', '.join(sem_pk[:8])}. "
                        f"Ensaiar com `dba.ensaiar('{nome}', ...)` e regularizar a migração (ou arquivar tabela temporária)."
                    ),
                    contexto=json.dumps({"banco": nome, "sem_pk": sem_pk}, ensure_ascii=False),
                    prioridade="media",
                    arquivos_sugeridos="gateway/dba.py",
                    origem=AGENTE,
                )
                if not d.get("duplicada"):
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="tabela_sem_pk", alvo=nome, severidade="media",
                        detalhe=f"{len(sem_pk)} tabela(s) sem PK: {', '.join(sem_pk[:4])}",
                        acao_tomada=f"Delegado para 🌾 Perséfone ({d['delegacao_id']})",
                        delegacao_id=d["delegacao_id"], status="delegado",
                    ))
            elif not b.get("erro"):
                for r_del in db.query(
                    "SELECT delegacao_id FROM atlas_delegacoes WHERE alvo=? AND status IN ('pendente','em_andamento')",
                    (f"demeter:{nome}:sem_pk",),
                ):
                    atlas.atualizar_delegacao(
                        r_del["delegacao_id"],
                        status="concluida",
                        resolucao=f"Autocura Deméter: {nome} agora possui 0 tabelas sem chave primária",
                    )

            if sem_fk and orfaos > 0:
                resumo_cols = [f"{x['tabela']}.{x['coluna']}→{x['pai']} ({x['orfaos']} órfãos)" for x in sem_fk[:5]]
                d = atlas.criar_delegacao(
                    alvo=f"demeter:{nome}:orfaos_fk",
                    titulo=f"[Deméter] {nome}: {len(sem_fk)} coluna(s) sem FK ({orfaos} órfãos)",
                    acao_pedida=(
                        f"Banco {nome} tem colunas apontando para outras tabelas sem FOREIGN KEY e com registros órfãos: "
                        f"{'; '.join(resumo_cols)}. Higienizar órfãos ou registrar na lista de ligações da app."
                    ),
                    contexto=json.dumps(sem_fk[:10], ensure_ascii=False)[:1400],
                    prioridade="alta",
                    arquivos_sugeridos="gateway/dba.py",
                    origem=AGENTE,
                )
                if not d.get("duplicada"):
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="orfaos_sem_fk", alvo=nome, severidade="alta",
                        detalhe="; ".join(resumo_cols[:2]),
                        acao_tomada=f"Delegado para 🌾 Perséfone ({d['delegacao_id']})",
                        delegacao_id=d["delegacao_id"], status="delegado",
                    ))
            elif not b.get("erro"):
                for r_del in db.query(
                    "SELECT delegacao_id FROM atlas_delegacoes WHERE alvo=? AND status IN ('pendente','em_andamento')",
                    (f"demeter:{nome}:orfaos_fk",),
                ):
                    atlas.atualizar_delegacao(
                        r_del["delegacao_id"],
                        status="concluida",
                        resolucao=f"Autocura Deméter: {nome} agora possui 0 colunas sem FK com órfãos",
                    )

            bk = b.get("backup") or {}
            if bk and bk.get("conferido") is False:
                d = atlas.criar_delegacao(
                    alvo=f"demeter:{nome}:backup_falho",
                    titulo=f"[Deméter] Backup diário de {nome} falhou na conferência",
                    acao_pedida=(
                        f"Backup do banco {nome} falhou (`{bk.get('erro') or 'não conferido'}`). "
                        f"Verificar se o banco está vazio/sem tabelas ou se há erro no `pg_dump`/`pg_restore` em `gateway/backup.py`."
                    ),
                    contexto=json.dumps(bk, ensure_ascii=False),
                    prioridade="alta",
                    arquivos_sugeridos="gateway/backup.py",
                    origem=AGENTE,
                )
                if not d.get("duplicada"):
                    acoes.append(panteao.registrar_acao(
                        agente=AGENTE, tipo="backup_banco_falho", alvo=nome, severidade="alta",
                        detalhe=str(bk.get("erro") or "dump não conferido"),
                        acao_tomada=f"Delegado para 🌾 Perséfone ({d['delegacao_id']})",
                        delegacao_id=d["delegacao_id"], status="delegado",
                    ))
            elif bk and bk.get("conferido") is True:
                for r_del in db.query(
                    "SELECT delegacao_id FROM atlas_delegacoes WHERE alvo=? AND status IN ('pendente','em_andamento')",
                    (f"demeter:{nome}:backup_falho",),
                ):
                    atlas.atualizar_delegacao(
                        r_del["delegacao_id"],
                        status="concluida",
                        resolucao=f"Autocura Deméter: backup diário de {nome} conferido com sucesso",
                    )

        av = slos_agente(s)
        fim = time.time()
        resumo = f"{s['total_bancos']} bancos ({s['total_mb']:.0f} MB) · saúde {s['score_bancos_pct']}% · {s['tabelas_sem_pk']} sem PK · {s['orfaos_total']} órfãos"
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {"ok": True, "saude": s, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"], "acoes": acoes, "duracao_s": round(fim - inicio, 1)}
    finally:
        _lock.release()


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    panteao.marcar_passo(AGENTE, "fila_ia", "postgres", "Consultando LLM local (P3) para análise dos bancos...")
    s = coletar_saude()
    resumo_b = [
        {"banco": b["banco"], "mb": b["mb"], "score": b["score_pct"], "tabelas": b["tabelas"], "fks": b["ligacoes"],
         "sem_pk": len(b["sem_chave_primaria"]), "sem_fk": len(b["sem_ligacao"]), "orfaos": b["orfaos_total"],
         "backup_ok": (b.get("backup") or {}).get("conferido")}
        for b in s["bancos"]
    ]
    prompt = (
        "Você é 🌿 Deméter, guardiã dos bancos PostgreSQL do Mac Mini. Sua parceira N2 é 🌾 Perséfone.\n"
        "Analise a saúde dos bancos abaixo e responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"SAÚDE GLOBAL: {s['score_bancos_pct']}% ({s['total_mb']} MB)\nBANCOS:\n{json.dumps(resumo_b, ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t))
    resp = fn(prompt, "análise de bancos PostgreSQL")
    if not resp.get("ok"):
        panteao.marcar_passo(AGENTE, "vigiando", "", f"Falha IA: {resp.get('error', '?')}")
        return {"ok": False, "error": resp.get("error")}
    dados = atlas._extrair_json(resp.get("response", ""))
    if not isinstance(dados, dict):
        dados = {"diagnostico": str(resp.get("response", ""))[:400], "acoes_imediatas": []}
    diag = {"quando": time.time(), "modelo": resp.get("model"), "task_id": resp.get("task_id"),
            "diagnostico": str(dados.get("diagnostico") or "")[:400],
            "acoes_imediatas": [str(x)[:200] for x in (dados.get("acoes_imediatas") or [])[:5]]}
    db.kv_set(f"{AGENTE}_diagnostico", diag)
    did = None
    if dados.get("delegar_n2") and dados.get("tarefa_n2_titulo"):
        d = atlas.criar_delegacao(
            alvo="demeter:postgres", titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"], prioridade="media", origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE, tipo="diagnostico_ia", alvo="postgres", severidade="baixa",
        detalhe=diag["diagnostico"][:300], acao_tomada="Diagnóstico de bancos gerado via LLM",
        modelo=resp.get("model"), task_id=resp.get("task_id"), delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Análise dos bancos concluída")
    return {"ok": True, **diag}


def estado_completo() -> dict:
    s = coletar_saude()
    av = slos_agente(s)
    return panteao.estado_agente_generico(AGENTE, _worker, extra={"saude": s, "slos": av["slos"], "nota_slos_pct": av["nota_slos_pct"]})


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(85)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:
                log.warning("Deméter erro na ronda: %s", e, exc_info=True)
            time.sleep(max(300, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="demeter-agente", daemon=True)
    _worker.start()
    return _worker
