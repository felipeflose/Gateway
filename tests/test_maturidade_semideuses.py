"""Testes do Motor de Maturidade dos Semideuses: 100 métricas reais por app → Nível 0 a 5."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gateway import db, main, maturidade_semideuses, registry, semideuses, socrates, tempo_real


def _criar_app_teste(tmp_path: Path, nome: str = "falador", *, rica: bool = True) -> Path:
    repo = tmp_path / nome
    repo.mkdir(exist_ok=True)
    (repo / "app").mkdir(exist_ok=True)
    if rica:
        (repo / "README.md").write_text("# App\nDocumentação.\n", encoding="utf-8")
        (repo / "AGENTS.md").write_text("# Regras\n", encoding="utf-8")
        (repo / ".gitignore").write_text(".env\n__pycache__/\n", encoding="utf-8")
        (repo / "requirements.txt").write_text("fastapi>=0.135.0\n", encoding="utf-8")
        (repo / "gateway.app.json").write_text("{}", encoding="utf-8")
        (repo / ".venv").mkdir(exist_ok=True)
        (repo / "logs").mkdir(exist_ok=True)
        (repo / "scripts").mkdir(exist_ok=True)
        (repo / "app" / "main.py").write_text(
            "import logging, os\n"
            "from fastapi import FastAPI\n"
            "log = logging.getLogger(__name__)\n"
            "app = FastAPI()\n"
            "GW = os.getenv('GATEWAY_URL', 'http://127.0.0.1:3050')\n"
            "client_ref = 'ref-1'\n"
            "@app.get('/health')\n"
            "def health(): return {'ok': True}\n"
            "@app.get('/semideus')\n"
            "def semideus_router(): return {'ok': True}\n",
            encoding="utf-8",
        )
        (repo / "tests").mkdir(exist_ok=True)
        (repo / "tests" / "conftest.py").write_text("# fixtures\n", encoding="utf-8")
        (repo / "tests" / "test_api.py").write_text("from fastapi.testclient import TestClient\ndef test_ok(): assert True\n", encoding="utf-8")
        (repo / "tests" / "test_semideus_router.py").write_text("def test_semi(): assert True\n", encoding="utf-8")
        (repo / "tests" / "test_core.py").write_text("def test_c(): assert True\n", encoding="utf-8")
        manifest = {
            "name": nome,
            "description": f"Projeto {nome}",
            "owner": "felipe",
            "repo_path": str(repo),
            "jira_epic": "KAN-122",
            "processes": [{"label": f"com.flose.{nome}", "port": 8051}],
            "ai": {"models": ["qwen2.5:7b"], "max_calls_per_min": 30},
            "whatsapp": {"group": "123@g.us", "rate_limit_per_min": 20},
            "catalog": {"tables": ["itens"]},
            "disk": {"archive": ["data/videos"]},
            "sdlc": {"pasta": str(repo), "testes": "pytest -q"},
        }
    else:
        (repo / "app" / "main.py").write_text("x = 1\n", encoding="utf-8")
        manifest = {
            "name": nome,
            "sdlc": {"pasta": str(repo)},
        }

    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 1, 1)",
        (nome, json.dumps(manifest)),
    )
    maturidade_semideuses.limpar_cache()
    return repo


@pytest.mark.parametrize(
    ("pct", "esperado_int", "esperado_nome"),
    [
        (0.0, 0, "Embrionário"),
        (19.9, 0, "Embrionário"),
        (20.0, 1, "Inicial"),
        (39.9, 1, "Inicial"),
        (40.0, 2, "Gerenciado"),
        (59.9, 2, "Gerenciado"),
        (60.0, 3, "Definido"),
        (74.9, 3, "Definido"),
        (75.0, 4, "Controlado"),
        (89.9, 4, "Controlado"),
        (90.0, 5, "Otimizado"),
        (100.0, 5, "Otimizado"),
    ],
)
def test_escala_maturidade_0_a_5(pct, esperado_int, esperado_nome):
    nv = maturidade_semideuses.classificar_nivel(pct)
    assert nv["nivel_int"] == esperado_int
    assert nv["nome"] == esperado_nome
    assert 0.0 <= nv["nivel_float"] <= 5.0
    if esperado_int < 5:
        assert nv["proximo_nivel"] == esperado_int + 1
        assert nv["falta_pct"] > 0
    else:
        assert nv["proximo_nivel"] is None
        assert nv["falta_pct"] == 0.0


def test_exatamente_100_metricas_10x10_e_diferenciacao_real(tmp_path):
    _criar_app_teste(tmp_path, "falador", rica=True)
    _criar_app_teste(tmp_path, "investigador", rica=False)

    snap_p = {"apps": [{"name": "falador", "processes": [{"running": True, "port_open": True}]}]}
    snap_d = {
        "backup": {"idade_h": 2.0},
        "bancos": [{
            "banco": "falador_db", "score_pct": 95.0, "sem_chave_primaria": [],
            "sem_ligacao": [], "orfaos_total": 0, "cache_hit_pct": 99.5,
            "mb": 12.0, "tem_diagrama_svg": True, "backup": {"conferido": True},
        }],
    }

    r_boa = maturidade_semideuses.calcular_maturidade_app("falador", forcar=True, snap_procs=snap_p, snap_demeter=snap_d)
    r_fraca = maturidade_semideuses.calcular_maturidade_app("investigador", forcar=True, snap_procs={"apps": []}, snap_demeter={"bancos": []})

    for r in (r_boa, r_fraca):
        mets = r["metricas"]
        assert len(mets) == 100
        assert r["total_metricas"] == 100
        assert len(r["dimensoes"]) == 10
        assert all(d["total"] == 10 for d in r["dimensoes"])
        assert [m["codigo"] for m in mets] == [f"M{i:03d}" for i in range(1, 101)]
        assert len({m["id"] for m in mets}) == 100
        for m in mets:
            assert m["status"] in ("ok", "warn", "bad")
            assert len(m["o_que_e"]) >= 10
            assert len(m["por_que_importa"]) >= 10
            assert len(m["como_subir"]) >= 10
        assert 0 <= r["nivel_int"] <= 5
        assert 0.0 <= r["nivel_float"] <= 5.0
        assert 0.0 <= r["nota_pct"] <= 100.0

    # App bem estruturada deve ter nota e nível significativamente maiores que a app mínima
    assert r_boa["nota_pct"] > r_fraca["nota_pct"] + 20.0
    assert r_boa["nivel_int"] > r_fraca["nivel_int"]

    # Persistência no banco + reload rápido + histórico
    row = db.one("SELECT app, nivel_int, total_metricas FROM semideus_maturidade WHERE app='falador'")
    assert row and row["total_metricas"] == 100 and row["nivel_int"] == r_boa["nivel_int"]
    hist = maturidade_semideuses.historico_app("falador")
    assert len(hist) >= 1

    completo = maturidade_semideuses.obter_maturidade_completa("falador", forcar=False)
    assert len(completo["metricas"]) == 100
    assert len(completo["escala"]) == 6
    assert len(completo["historico"]) >= 1


def test_rotas_http_semideuses_maturidade(tmp_path, monkeypatch):
    _criar_app_teste(tmp_path, "falador", rica=True)
    _criar_app_teste(tmp_path, "investigador", rica=False)
    monkeypatch.setattr(maturidade_semideuses.procs, "launchd_jobs", lambda: [])
    monkeypatch.setattr(
        maturidade_semideuses.procs,
        "snapshot",
        lambda: {"apps": [{"name": "falador", "processes": [{"running": True, "port_open": True}]}]},
    )
    monkeypatch.setattr(
        maturidade_semideuses.demeter,
        "coletar_saude",
        lambda: {"backup": {"idade_h": 1.0}, "bancos": []},
    )

    c = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}

    # POST recalcular exige admin
    assert c.post("/v1/admin/semideuses/maturidade/recalcular").status_code == 401
    r_rec = c.post("/v1/admin/semideuses/maturidade/recalcular", headers=hdr)
    assert r_rec.status_code == 200
    body = r_rec.json()
    assert body["total_semideuses"] == 2
    assert body["total_metricas_por_semideus"] == 100
    assert body["total_metricas_ecossistema"] == 200
    assert len(body["ranking"]) == 2

    # GET admin ranking + público e admin por app
    r_rk_adm = c.get("/v1/admin/semideuses/maturidade", headers=hdr)
    assert r_rk_adm.status_code == 200
    assert r_rk_adm.json()["total_semideuses"] == 2

    r_pub = c.get("/v1/semideuses/falador/maturidade")
    assert r_pub.status_code == 200
    d_pub = r_pub.json()
    assert d_pub["app"] == "falador"
    assert len(d_pub["metricas"]) == 100
    assert len(d_pub["dimensoes"]) == 10

    r_adm = c.get("/v1/admin/semideuses/investigador/maturidade", headers=hdr)
    assert r_adm.status_code == 200
    assert len(r_adm.json()["metricas"]) == 100

    # App inexistente → 404
    assert c.get("/v1/semideuses/nao-existe/maturidade").status_code == 404

    # Ranking público
    r_rk = c.get("/v1/semideuses/maturidade")
    assert r_rk.status_code == 200
    assert r_rk.json()["total_metricas_por_semideus"] == 100

    # /v1/meu-semideus/maturidade com token de app (app nova pois _criar_app_teste já inseriu falador sem token)
    (tmp_path / "pilulas").mkdir(exist_ok=True)
    _, app_tok = registry.register({
        "name": "pilulas",
        "description": "Pilulas",
        "owner": "felipe",
        "jira_epic": "KAN-30",
        "sdlc": {"pasta": str(tmp_path / "pilulas"), "testes": "pytest -q"},
    })
    assert app_tok
    r_meu = c.get("/v1/meu-semideus/maturidade", headers={"Authorization": f"Bearer {app_tok}"})
    assert r_meu.status_code == 200
    assert len(r_meu.json()["metricas"]) == 100


def test_integracao_chat_socrates_tempo_real_e_painel(tmp_path):
    _criar_app_teste(tmp_path, "investigador", rica=False)
    maturidade_semideuses.calcular_maturidade_app("investigador", forcar=True, snap_procs={"apps": []}, snap_demeter={"bancos": []})

    # 1. listar_semideuses inclui resumo da maturidade
    lista = semideuses.listar_semideuses()
    inv = next(x for x in lista if x["app"] == "investigador")
    assert inv["maturidade"] is not None
    assert inv["maturidade"]["total_metricas"] == 100

    # 2. Chat do Semideus responde maturidade instantaneamente sem chamar LLM
    resp = semideuses.conversar("investigador", "Qual o meu nível de maturidade nas 100 métricas?")
    assert resp["ok"] is True
    assert "Nível" in resp["resposta"]
    assert "/100 métricas OK" in resp["resposta"]

    # 3. Sócrates gera KPI semideus:investigador:maturidade
    pan_fake = {
        "agentes": [],
        "semideuses": [{"app": "investigador", "nome": "Perseu", "icone": "🔭", "slos": [], "maturidade": inv["maturidade"]}],
        "resumo_global": {"delegacoes_pendentes": 0},
    }
    kpis = socrates.coletar_todos_kpis(pan=pan_fake)["kpis"]
    km = next((k for k in kpis if k["kpi_id"] == "semideus:investigador:maturidade"), None)
    assert km is not None
    assert "Nível" in km["valor"]
    assert km["ok"] is False  # app mínima está abaixo do Nível 4 (75%)

    # 4. Explicação em tempo_real.py
    exp = tempo_real.explicar_metrica("semideus_maturidade")
    assert "100 métricas" in exp["o_que_e"]

    # 5. Painel HTML tem o explorador de 100 métricas e filtro JS
    html = (Path(__file__).resolve().parents[1] / "gateway" / "panel.html").read_text(encoding="utf-8")
    assert "semiFiltrarMetricas" in html
    assert "/v1/admin/semideuses/maturidade/recalcular" in html
    assert "Explorador das 100 Métricas Reais" in html
