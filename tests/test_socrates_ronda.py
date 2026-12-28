"""A ronda do Sócrates: passa por TODAS as métricas guardadas, sem abrir card nem delegação."""
import json

import pytest

from gateway import db, socrates_ronda as sr


def _m(codigo, status):
    return {"codigo": codigo, "nome": f"nome {codigo}", "valor": "5", "meta": "= 0", "status": status}


@pytest.fixture
def base():
    db.execute("INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES('app1', '{}', 'active', 0, 0)")
    cols = "nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, dimensoes_json, metricas_json, alavancas_json, calculado_em"
    db.execute(f"INSERT INTO agente_maturidade(agente, {cols}) VALUES('hercules', 4, 4, 90, 1, 2, '[]', ?, '[]', 0)",
               (json.dumps([_m("HRC-001", "ok"), _m("HRC-002", "bad")]),))
    db.execute(f"INSERT INTO semideus_maturidade(app, {cols}) VALUES('app1', 1, 1, 0, 0, 1, '[]', ?, '[]', 0)",
               (json.dumps([_m("APP-001", "warn")]),))
    db.execute(f"INSERT INTO tartaro_maturidade(escopo, {cols}, dominios_json) VALUES('global', 1, 1, 0, 0, 1, '[]', ?, '[]', 0, '[]')",
               (json.dumps([_m("TAR-001", "bad")]),))


def test_junta_as_tres_tabelas_com_o_pior_primeiro(base):
    assert [(d, m["codigo"]) for d, m in sr.todas()] == [
        ("hercules", "HRC-002"), ("tartaro", "TAR-001"), ("app1", "APP-001"), ("hercules", "HRC-001")]


def test_pergunta_muda_com_a_situacao_e_nunca_elogia():
    ruim, morna, verde = (sr.pergunta("hercules", _m("HRC-001", s)) for s in ("bad", "warn", "ok"))
    assert ruim == "hercules, HRC-001 (nome HRC-001) está em 5 e a meta é = 0. Você sabia e deixou, ou nem olhou?"
    assert morna == "hercules, HRC-001 (nome HRC-001) está em 5 e a meta é = 0. Quase bom é bom para quem?"
    assert verde == "hercules, HRC-001 (nome HRC-001) está em 5 e a meta é = 0. Está verde: quem conferiu, além de você?"


def test_ronda_passa_por_todas_e_recomeca(base):
    vistas = []
    for _ in range(2):
        r = sr.passo(100.0, quantas=3)
        vistas += [p["codigo"] for p in r["perguntas"]]
    assert vistas == ["HRC-002", "TAR-001", "APP-001", "HRC-001"]
    assert r["voltas"] == 1 and r["cursor"] == 0
    assert sr.passo(200.0, quantas=3)["perguntas"][0]["codigo"] == "HRC-002"


def test_guarda_no_kv_com_as_contas(base):
    r = sr.passo(100.0, quantas=1)
    assert r == db.kv_get("socrates_ronda")
    assert r["perguntas"] == [{"dono": "hercules", "codigo": "HRC-002", "status": "bad", "pergunta": sr.pergunta("hercules", _m("HRC-002", "bad"))}]
    assert (r["total"], r["fora"], r["cursor"], r["voltas"], r["ts"]) == (4, 3, 1, 0, 100.0)


def test_nao_vira_interrogatorio_nem_delegacao(base):
    sr.passo(100.0)
    assert db.one("SELECT COUNT(*) n FROM socrates_interrogatorios")["n"] == 0
    assert db.one("SELECT COUNT(*) n FROM atlas_delegacoes")["n"] == 0


def test_sem_metricas_nao_quebra():
    r = sr.passo(100.0)
    assert r["total"] == 0 and r["perguntas"] == [] and r["cursor"] == 0
