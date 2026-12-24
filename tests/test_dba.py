"""Agente de banco (gateway/dba.py): auditar acha o que falta, ensaiar não toca o banco de verdade."""
import subprocess
import uuid

import pytest

from gateway import dba

psycopg2 = pytest.importorskip("psycopg2")


def _pg_ok() -> bool:
    try:
        with dba._con("postgres"):
            pass
        return True
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not _pg_ok(), reason="PostgreSQL do Mac fora do ar")


@pytest.fixture
def banco():
    nome = f"dba_teste_{uuid.uuid4().hex[:8]}"
    subprocess.run([dba._bin("createdb"), nome], check=True, capture_output=True)
    with dba._con(nome) as c, c.cursor() as cur:
        cur.execute("""
            CREATE TABLE jobs (job_id TEXT PRIMARY KEY, message_id TEXT);
            CREATE TABLE analises (job_id TEXT PRIMARY KEY, texto TEXT);
            CREATE TABLE events (id SERIAL PRIMARY KEY, job_id TEXT);
            CREATE TABLE ligada (id SERIAL PRIMARY KEY, job_id TEXT REFERENCES jobs(job_id));
            CREATE TABLE solta (job_id TEXT, n INT);
            INSERT INTO jobs VALUES ('a', 'm1');
            INSERT INTO events (job_id) VALUES ('a'), ('fantasma');
        """)
    try:
        yield nome
    finally:
        subprocess.run([dba._bin("dropdb"), "--if-exists", nome], capture_output=True)


def test_auditar_acha_sem_chave_e_sem_ligacao(banco):
    a = dba.auditar(banco)
    assert a["sem_chave_primaria"] == ["solta"]
    assert a["ligacoes"] == 1
    sem = {(s["tabela"], s["coluna"]): s for s in a["sem_ligacao"]}
    assert sem[("events", "job_id")]["pai"] == "jobs.job_id"
    assert sem[("events", "job_id")]["orfaos"] == 1                  # 'fantasma'
    assert ("analises", "job_id") in sem                              # 1 para 1: a chave dela aponta para jobs
    assert ("jobs", "job_id") not in sem                              # jobs é a casa do job_id
    assert ("ligada", "job_id") not in sem                            # já tem FOREIGN KEY
    assert not any(c in ("id",) for _, c in sem)                      # nome genérico não aponta para ninguém


def test_auditar_respeita_ignorar(banco, monkeypatch):
    monkeypatch.setitem(dba.IGNORAR, banco, {"events.job_id"})
    sem = {(s["tabela"], s["coluna"]) for s in dba.auditar(banco)["sem_ligacao"]}
    assert ("events", "job_id") not in sem


def test_banco_externo_nao_se_audita():
    assert dba.auditar("openmetadata_db")["externo"] is True


def test_ensaio_nao_toca_o_banco_de_verdade(banco):
    r = dba.ensaiar(banco, "DELETE FROM events WHERE job_id='fantasma'; "
                           "ALTER TABLE events ADD FOREIGN KEY (job_id) REFERENCES jobs(job_id); "
                           "CREATE TABLE nova (id INT PRIMARY KEY);")
    assert r["ok"] is True
    assert r["mudou"] == {"events": {"antes": 2, "depois": 1}}
    assert r["tabelas_novas"] == ["nova"]
    a = dba.auditar(banco)                                            # o de verdade continua igual
    assert a["ligacoes"] == 1 and a["tabelas"] == 5
    assert r["copia"] not in dba.bancos()                             # a cópia foi apagada


def test_ensaio_conta_o_erro_sem_quebrar(banco):
    r = dba.ensaiar(banco, "ALTER TABLE events ADD FOREIGN KEY (job_id) REFERENCES jobs(job_id);")
    assert r["ok"] is False and "foreign key" in r["erro"].lower()   # o órfão 'fantasma' impede
    assert r["copia"] not in dba.bancos()


def test_ignorar_documenta_colunas_nao_fk_gateway_e_falador():
    """Colunas independentes ou documentadas em core/ligacoes.py não geram falsos órfãos no Deméter."""
    assert {"atlas_ocorrencias.erro_id", "tartaro_erros.agente", "semideuses_milagres.card_key"} <= dba.IGNORAR["gateway_db"]
    assert {"llm_requests.task_id", "governance_lineage_registry.edge_id", "video_production_runs.filename"} <= dba.IGNORAR["falador_db"]
    assert "ts" in dba.GENERICOS


def test_copias_de_qa_e_dev_ficam_fora_da_auditoria_da_prod(monkeypatch):
    class _Cur:
        def __enter__(self): return self
        def __exit__(self, *a): return False

    class _Con(_Cur):
        def cursor(self): return _Cur()

    monkeypatch.setattr(dba, "_con", lambda nome: _Con())
    monkeypatch.setattr(dba, "_q", lambda cur, sql, *a: [("gateway_db",), ("gateway_qa_db",), ("gateway_dev_db",), ("falador_db",)])
    monkeypatch.delenv("GATEWAY_AMBIENTE", raising=False)
    assert dba.bancos() == ["falador_db", "gateway_db"]
    monkeypatch.setenv("GATEWAY_AMBIENTE", "qa")
    assert dba.bancos() == ["falador_db", "gateway_db", "gateway_qa_db"]     # a prod nunca é cópia
    assert dba._ignorados("gateway_qa_db") == dba.IGNORAR.get("gateway_db", set())
