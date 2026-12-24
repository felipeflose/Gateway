"""Agente de banco do Gateway (03/12/2026, Felipe: "cria um agente focado em banco de dados... você precisa criar as
ferramentas"). Cuida de TODOS os bancos do PostgreSQL do Mac (gateway_db e o <app>_db de cada app).

Ferramentas:
  * auditar(banco): tabela sem chave primária, coluna que aponta para outra tabela sem FOREIGN KEY (com quantos
    órfãos ela tem hoje) e quantas ligações o banco tem. "Aponta" = mesmo nome da chave primária de uma só coluna de
    outra tabela (job_id → jobs.job_id), ou conceito conhecido (model/model_tag → modelos.nome, app → apps.name).
  * ensaiar(banco, sql | aplicar=função): copia o banco, aplica a mudança NA CÓPIA, compara a contagem de linhas de
    cada tabela antes e depois, e apaga a cópia. O banco de verdade não é tocado.
  * diagrama(banco): docs/diagramas/<banco>.png e .svg, desenhado das ligações reais (precisa do Graphviz).
Rotina: audita todos os bancos 1 vez por dia (e logo ao ligar se a última tem mais de 26 h); guarda em kv
`dba_auditoria`; avisa o grupo admin só quando aparece problema NOVO (tabela sem chave primária a mais, coluna nova
sem ligação). Rotas: GET /v1/admin/bancos · POST /v1/admin/bancos/{banco}/auditar · POST .../diagrama.
CLI: scripts/gw db-auditar [banco] · scripts/gw db-ensaio <banco> <arquivo.sql> · scripts/gw db-diagrama <banco>.
Nunca apaga dado nem muda banco de verdade: aplicar a ligação é do dono do banco (lista de ligações da app).
"""
from __future__ import annotations

import html
import logging
import os
import subprocess
import threading
import time
from collections import defaultdict
from pathlib import Path
from typing import Callable, Optional

from . import ambiente, audit, db

log = logging.getLogger("gateway.dba")

BIN = "/opt/homebrew/opt/postgresql@16/bin"
HOST = os.environ.get("GATEWAY_DBA_PG_HOST", "postgresql://felipeflose@localhost:5432")
DIAGRAMAS = Path(__file__).resolve().parents[1] / "docs" / "diagramas"
KV = "dba_auditoria"
CONCEITOS = {"model": ("modelos", "nome"), "model_tag": ("modelos", "nome"), "app": ("apps", "name")}
# sem ligação DE PROPÓSITO (decidido e documentado no dono do banco); a auditoria não acusa estes
IGNORAR = {
    "gateway_db": {
        "ai_usage.model",                     # modelo de provedor externo (gemini...), não do Mac
        "atlas_ocorrencias.erro_id",          # PK própria de atlas_ocorrencias (hash independente de tartaro_erros)
        "curas_manuais.agente",               # aceita chamadores/agentes livres fora de agente_maturidade
        "hercules_trabalhos.agente",          # aceita chamadores/agentes livres (sdlc, perseu, roteirista...)
        "panteao_acoes.agente",               # inclui 'semideus' e executores fora de agente_maturidade
        "tartaro_erros.agente",               # inclui apps e chamadores arbitrários (investigador, sdlc...)
        "semideuses_milagres.card_key",       # chave Jira polimórfica (iris_cards, odisseu_cards ou Jira direto)
    },
    "falador_db": {
        "source_pdfs.doc_sha",                # hash do ARQUIVO; o de source_documents é do TEXTO
        "script_attempt_texts.doc_sha",       # roteiro gravado antes do documento (core/ligacoes.py)
        "llm_requests.task_id",               # aponta para fila antiga ou ai_tasks do gateway_db (core/ligacoes.py)
        "governance_lineage_registry.edge_id",  # PK própria de linhagem OM (openmetadata_governance.py)
        "pipeline_runs.filename",             # filename: o ledger não tem todos os arquivos (core/ligacoes.py)
        "processed_news_ledger_copia_20261202.filename",
        "produced_videos_catalog.filename",
        "script_attempt_texts.filename",
        "script_attempts.filename",
        "source_documents.filename",
        "source_pdfs.filename",
        "video_production_runs.filename",
        "video_refinement_queue.filename",
    },
    "investigador_db": {"jobs.message_id"},               # mensagem que PEDIU o job; respostas guarda as respostas
}
# banco de produto de terceiro (o esquema é do OpenMetadata, não nosso): não se audita ligação
EXTERNOS = {"openmetadata_db"}
# nome genérico demais para dizer que aponta para outra tabela (id, key, name, ts...)
GENERICOS = {"id", "id_", "key", "name", "name_", "nome", "version", "checksum", "entitytype", "created_at", "updated_at", "ts"}
_lock = threading.Lock()


def _radical(col: str) -> str:
    """job_id → job, edge_id → edge, message_id → message."""
    for fim in ("_id", "_key", "_sha", "id"):
        if col.endswith(fim) and len(col) > len(fim):
            return col[: -len(fim)].rstrip("_")
    return col


def _pais(col: str, t: str, donos: dict, tabelas: list, propria: bool = False) -> list[tuple[str, str]]:
    """Para onde a coluna aponta. Vários donos da mesma chave (ou a coluna é a chave da própria tabela, 1 para 1 como
    analises.job_id → jobs): fica o que tem o nome da coluna (job_id → jobs); se nenhum tiver, não se acusa."""
    if col in CONCEITOS and CONCEITOS[col][0] in tabelas and CONCEITOS[col][0] != t:
        return [CONCEITOS[col]]
    if col in GENERICOS:
        return []
    cand = [p for p in donos.get(col, []) if p != t]
    if propria and _radical(col) in t:
        return []                                   # é a casa da própria chave (jobs.job_id, ai_tasks.task_id)
    if len(cand) > 1 or propria:
        r = _radical(col)
        cand = sorted((p for p in cand if r and r in p), key=len)
    return [(p, col) for p in cand]


def _bin(nome: str) -> str:
    p = os.path.join(BIN, nome)
    return p if os.path.exists(p) else nome


def _con(banco: str):
    """Conexão em autocommit que fecha no fim do `with` (o `with` do psycopg2 abriria transação e não fecharia)."""
    import contextlib
    import psycopg2
    c = psycopg2.connect(f"{HOST}/{banco}", connect_timeout=5)
    c.autocommit = True
    return contextlib.closing(c)


def _q(cur, sql: str, params=()) -> list[tuple]:
    cur.execute(sql, params)
    return cur.fetchall()


def bancos() -> list[str]:
    with _con("postgres") as c, c.cursor() as cur:
        nomes = [r[0] for r in _q(cur, "SELECT datname FROM pg_database WHERE NOT datistemplate")]
    fora = ambiente.copias(os.environ) | {"postgres"}
    return sorted(n for n in nomes if n not in fora and not n.endswith("_test")
                  and not n.startswith(("ensaio_", "dba_teste_", "restauro_")))


def _ignorados(banco: str) -> set[str]:
    # o QA e o dev têm o mesmo esquema da prod: o que é sem ligação de propósito lá é aqui também
    return IGNORAR.get("gateway_db" if banco in {b for _, b in ambiente.AMBIENTES.values()} else banco, set())


def _estrutura(cur) -> tuple[list[str], dict, list[tuple], dict]:
    tabelas = [r[0] for r in _q(cur, "SELECT table_name FROM information_schema.tables WHERE table_schema='public' "
                                     "AND table_type='BASE TABLE' ORDER BY 1")]
    pks: dict[str, list[str]] = defaultdict(list)
    for t, c in _q(cur, "SELECT tc.table_name, kc.column_name FROM information_schema.table_constraints tc "
                        "JOIN information_schema.key_column_usage kc ON kc.constraint_name=tc.constraint_name "
                        "AND kc.table_name=tc.table_name WHERE tc.constraint_type='PRIMARY KEY' "
                        "AND tc.table_schema='public' ORDER BY kc.ordinal_position"):
        pks[t].append(c)
    fks = _q(cur, "SELECT cl.relname, a.attname, pc.relname, pa.attname FROM pg_constraint co "
                  "JOIN pg_class cl ON cl.oid=co.conrelid JOIN pg_class pc ON pc.oid=co.confrelid "
                  "JOIN pg_attribute a ON a.attrelid=co.conrelid AND a.attnum=co.conkey[1] "
                  "JOIN pg_attribute pa ON pa.attrelid=co.confrelid AND pa.attnum=co.confkey[1] "
                  "WHERE co.contype='f' ORDER BY 1, 2")
    colunas: dict[str, list[str]] = defaultdict(list)
    for t, c in _q(cur, "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema='public' "
                        "ORDER BY ordinal_position"):
        colunas[t].append(c)
    return tabelas, pks, fks, colunas


def auditar(banco: str) -> dict:
    """O retrato do banco: sem chave primária, colunas que apontam para outra tabela sem ligação, ligações."""
    t0 = time.time()
    if banco in EXTERNOS:
        return {"banco": banco, "em": t0, "externo": True, "tabelas": 0, "ligacoes": 0, "sem_chave_primaria": [],
                "sem_ligacao": [], "segundos": 0.0}
    with _con(banco) as c, c.cursor() as cur:
        tabelas, pks, fks, colunas = _estrutura(cur)
        ligadas = {(f, col) for f, col, _, _ in fks}
        donos: dict[str, list[str]] = defaultdict(list)       # coluna → tabelas onde ela é a chave primária sozinha
        for t in tabelas:
            if len(pks.get(t, [])) == 1:
                donos[pks[t][0]].append(t)
        suspeitas = []
        for t in tabelas:
            for col in colunas[t]:
                if (t, col) in ligadas or f"{t}.{col}" in _ignorados(banco):
                    continue
                pais = _pais(col, t, donos, tabelas, propria=col in pks.get(t, []))
                if not pais:
                    continue
                pai, pcol = pais[0]
                orfaos = _q(cur, f'SELECT count(DISTINCT c."{col}") FROM "{t}" c WHERE c."{col}" IS NOT NULL AND NOT '
                                 f'EXISTS (SELECT 1 FROM "{pai}" p WHERE p."{pcol}"::text = c."{col}"::text)')[0][0]
                suspeitas.append({"tabela": t, "coluna": col, "pai": f"{pai}.{pcol}", "orfaos": int(orfaos),
                                  "outros_pais": [f"{p}.{pc}" for p, pc in pais[1:]]})
    return {"banco": banco, "em": t0, "tabelas": len(tabelas), "ligacoes": len(fks),
            "sem_chave_primaria": [t for t in tabelas if not pks.get(t)], "sem_ligacao": suspeitas,
            "segundos": round(time.time() - t0, 2)}


def _contagens(cur) -> dict[str, int]:
    tabelas = [r[0] for r in _q(cur, "SELECT table_name FROM information_schema.tables WHERE table_schema='public' "
                                     "AND table_type='BASE TABLE'")]
    return {t: _q(cur, f'SELECT count(*) FROM "{t}"')[0][0] for t in tabelas}


def ensaiar(banco: str, sql: Optional[str] = None, aplicar: Optional[Callable] = None) -> dict:
    """Aplica `sql` (ou `aplicar(cursor)`) numa CÓPIA do banco e diz o que mudou. A cópia é apagada no fim."""
    copia = f"ensaio_{banco}_{time.strftime('%H%M%S')}"[:63]
    t0 = time.time()
    res: dict = {"banco": banco, "copia": copia}
    subprocess.run([_bin("createdb"), copia], check=True, capture_output=True, timeout=60)
    try:
        dump = subprocess.Popen([_bin("pg_dump"), "-Fc", f"{HOST}/{banco}"], stdout=subprocess.PIPE)
        subprocess.run([_bin("pg_restore"), "--no-owner", "-d", f"{HOST}/{copia}"], stdin=dump.stdout,
                       capture_output=True, timeout=3600)
        dump.wait(timeout=3600)
        with _con(copia) as c, c.cursor() as cur:
            antes = _contagens(cur)
            try:
                if sql:
                    cur.execute(sql)
                if aplicar:
                    res["retorno"] = aplicar(cur)
                res["ok"] = True
            except Exception as e:  # noqa: BLE001
                res.update(ok=False, erro=str(e)[:500])
            depois = _contagens(cur)
        res["mudou"] = {t: {"antes": antes[t], "depois": n} for t, n in depois.items() if t in antes and antes[t] != n}
        res["tabelas_novas"] = sorted(set(depois) - set(antes))
    finally:
        subprocess.run([_bin("dropdb"), "--if-exists", copia], capture_output=True, timeout=120)
    res["segundos"] = round(time.time() - t0, 1)
    audit.record("core", "dba_ensaio", app="admin", target=banco, status="ok" if res.get("ok") else "error",
                 error=res.get("erro"))
    return res


def _dot(banco: str, tabelas, pks, fks) -> str:
    filhos: dict[str, int] = defaultdict(int)
    cols_fk: dict[str, list[str]] = defaultdict(list)
    for filho, col, pai, _ in fks:
        filhos[pai] += 1
        cols_fk[filho].append(col)
    ligadas = {f for f, *_ in fks} | {p for _, _, p, _ in fks}

    def caixa(t: str) -> str:
        hub = filhos[t] >= 3
        cor = "#1f6feb" if hub else ("#57606a" if t in ligadas else "#8c959f")
        linhas = [f'<tr><td bgcolor="{cor}"><font color="white"><b>{html.escape(t)}</b></font></td></tr>',
                  f'<tr><td align="left">🔑 {html.escape(", ".join(pks.get(t, [])) or "SEM CHAVE PRIMÁRIA")}</td></tr>']
        linhas += [f'<tr><td align="left">→ {html.escape(c)}</td></tr>' for c in sorted(set(cols_fk.get(t, [])))]
        if hub:
            linhas.append(f'<tr><td align="left"><i>{filhos[t]} ligações chegam aqui</i></td></tr>')
        return (f'"{t}" [label=<<table border="0" cellborder="1" cellspacing="0" cellpadding="4" '
                f'bgcolor="{"#ddf4ff" if hub else "#ffffff"}" color="{cor}">{"".join(linhas)}</table>>];')

    out = [f'digraph "{banco}" {{',
           '  graph [rankdir=LR, fontname="Helvetica", fontsize=22, labelloc=t, nodesep=0.25, ranksep=1.4, pad=0.4, '
           f'label=<<b>{banco}</b>: {len(tabelas)} tabelas, {len(fks)} ligações (FOREIGN KEY)>];',
           '  node [shape=plaintext, fontname="Helvetica", fontsize=11];',
           '  edge [color="#8c959f", arrowsize=0.6, fontname="Helvetica", fontsize=9, fontcolor="#57606a"];']
    out += ["  " + caixa(t) for t in tabelas if t in ligadas]
    soltas = [t for t in tabelas if t not in ligadas]
    if soltas:
        out.append('  subgraph cluster_soltas { label=<<b>sem ligação</b>>; style="rounded,dashed"; '
                   'color="#8c959f"; fontsize=14;')
        for i, t in enumerate(soltas):
            out.append("    " + caixa(t))
            if i >= 4:
                out.append(f'    "{soltas[i - 4]}" -> "{t}" [style=invis];')
        out.append("  }")
    for filho, col, pai, pcol in fks:
        out.append(f'  "{filho}" -> "{pai}" [label="{html.escape(col if col == pcol else f"{col} → {pcol}")}"];')
    out.append("}")
    return "\n".join(out)


def diagrama(banco: str) -> dict:
    with _con(banco) as c, c.cursor() as cur:
        tabelas, pks, fks, _ = _estrutura(cur)
    DIAGRAMAS.mkdir(parents=True, exist_ok=True)
    fonte = DIAGRAMAS / f"{banco}.dot"
    fonte.write_text(_dot(banco, tabelas, pks, fks), encoding="utf-8")
    for fmt in ("svg", "png"):
        subprocess.run(["dot", f"-T{fmt}", "-Gdpi=110", str(fonte), "-o", str(DIAGRAMAS / f"{banco}.{fmt}")],
                       check=True, capture_output=True, timeout=120)
    return {"banco": banco, "png": str(DIAGRAMAS / f"{banco}.png"), "svg": str(DIAGRAMAS / f"{banco}.svg"),
            "tabelas": len(tabelas), "ligacoes": len(fks)}


def _problemas(a: dict) -> set[str]:
    return ({f"{a['banco']}: {t} sem chave primária" for t in a.get("sem_chave_primaria", [])}
            | {f"{a['banco']}: {s['tabela']}.{s['coluna']} aponta para {s['pai']} sem ligação"
               for s in a.get("sem_ligacao", [])})


def rodar() -> dict:
    """Audita todos os bancos e avisa o grupo admin só do que é novo desde a última auditoria."""
    from . import whatsapp
    with _lock:
        anterior = db.kv_get(KV, {}) or {}
        resultado = {"em": time.time(), "bancos": {}}
        for b in bancos():
            try:
                resultado["bancos"][b] = auditar(b)
            except Exception as e:  # noqa: BLE001
                resultado["bancos"][b] = {"banco": b, "erro": str(e)[:300]}
        antes = set().union(*[_problemas(a) for a in (anterior.get("bancos") or {}).values() if "erro" not in a])
        agora = set().union(*[_problemas(a) for a in resultado["bancos"].values() if "erro" not in a])
        novos = sorted(agora - antes)
        resultado["novos"] = novos
        db.kv_set(KV, resultado)
        audit.record("core", "dba_auditoria", app="gateway", kind=f"{len(resultado['bancos'])} bancos",
                     status="ok" if not novos else "warn", error="; ".join(novos)[:300] or None)
        if novos and anterior:          # a primeira auditoria só registra o retrato; aviso é para o que piorou
            whatsapp.notify_admin("🗄️ Agente de banco: problema novo nos bancos\n" + "\n".join(f"• {n}" for n in novos[:10])
                                  + ("\n(veja GET /v1/admin/bancos)" if len(novos) > 10 else ""), key="dba")
        return resultado


def estado() -> dict:
    return db.kv_get(KV, {}) or {"erro": "nenhuma auditoria ainda"}


def _loop() -> None:
    while True:
        try:
            if time.time() - float((estado() or {}).get("em") or 0) > 26 * 3600:
                rodar()
        except Exception:  # noqa: BLE001
            log.exception("agente de banco")
        time.sleep(3600)


def start_worker() -> None:
    if os.environ.get("GATEWAY_DBA", "1") == "0":
        return
    threading.Thread(target=_loop, daemon=True, name="gateway-dba").start()
