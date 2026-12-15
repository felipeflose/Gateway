"""Testes do Motor de Maturidade 0–5 dos 14 Agentes do Gateway (1.400 métricas exclusivas)."""
from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from gateway import db, main, maturidade_agentes, maturidade_semideuses, panteao, socrates, tempo_real


def test_14_agentes_1400_metricas_unicas_e_zero_colisao_com_semideuses(monkeypatch):
    """Todos os 14 agentes geram exatas 100 métricas e 10 dimensões exclusivas (1.400 + 500 = 1.900 únicas)."""
    monkeypatch.setattr("gateway.procs.launchd_jobs", lambda: [])
    monkeypatch.setattr("gateway.demeter.coletar_saude", lambda: {"postgres_ativo": False, "bancos": [], "backup": {}})

    rank = maturidade_agentes.ranking_agentes(forcar=True, incluir_metricas=True)
    assert rank["total_agentes"] == 14
    assert rank["total_metricas_por_agente"] == 100
    assert rank["total_metricas_gateway"] == 1400
    assert rank["total_dimensoes_unicas"] == 140

    ids: list[str] = []
    codigos: list[str] = []
    nomes: list[str] = []
    dim_ids: list[str] = []
    dim_nomes: list[str] = []

    for item in rank["ranking"]:
        mets = item["metricas"]
        dims = item["dimensoes"]
        assert len(mets) == 100, f"{item['agente']} retornou {len(mets)} métricas"
        assert len(dims) == 10, f"{item['agente']} retornou {len(dims)} dimensões"
        assert 0 <= item["nivel_int"] <= 5
        assert 0.0 <= item["nota_pct"] <= 100.0
        for m in mets:
            assert m["o_que_e"] and m["por_que_importa"] and m["como_subir"]
            ids.append(m["id"])
            codigos.append(m["codigo"])
            nomes.append(m["nome"])
        for d in dims:
            dim_ids.append(d["id"])
            dim_nomes.append(d["nome"])

    assert len(set(ids)) == 1400
    assert len(set(codigos)) == 1400
    assert len(set(nomes)) == 1400
    assert len(set(dim_ids)) == 140
    assert len(set(dim_nomes)) == 140

    # Cross-check zero colisão com as 500 métricas dos 5 Semideuses = 1.900 únicas no ecossistema
    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        db.execute(
            "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, '{}', 'active', 0, 0)",
            (app,),
        )
    s_ids: list[str] = []
    s_cods: list[str] = []
    s_nomes: list[str] = []
    s_dims: list[str] = []
    p_snap = {"running": {}, "items": []}
    d_snap = {"postgres_ativo": False, "bancos": []}
    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        sr = maturidade_semideuses.calcular_maturidade_app(app, forcar=True, snap_procs=p_snap, snap_demeter=d_snap)
        s_ids.extend(m["id"] for m in sr["metricas"])
        s_cods.extend(m["codigo"] for m in sr["metricas"])
        s_nomes.extend(m["nome"] for m in sr["metricas"])
        s_dims.extend(d["id"] for d in sr["dimensoes"])

    assert len(set(ids + s_ids)) == 1900
    assert len(set(codigos + s_cods)) == 1900
    assert len(set(nomes + s_nomes)) == 1900
    assert len(set(dim_ids + s_dims)) == 190


def test_persistencia_e_fk_maturidade_agentes(monkeypatch):
    """Persistência em `agente_maturidade` + `agente_maturidade_hist` com PK e FK declaradas."""
    assert "agente_maturidade" in db.PKS
    assert "agente_maturidade_hist" in db.PKS
    assert any(f[0] == "agente_maturidade_hist" and f[2] == "agente_maturidade" for f in db.FKS)

    monkeypatch.setattr("gateway.procs.launchd_jobs", lambda: [])
    monkeypatch.setattr("gateway.demeter.coletar_saude", lambda: {"postgres_ativo": False, "bancos": [], "backup": {}})

    res = maturidade_agentes.calcular_maturidade_agente("cerbero", forcar=True)
    assert res["agente"] == "cerbero"
    assert res["prefixo"] == "CER"
    assert len(res["metricas"]) == 100

    salvo = maturidade_agentes.obter_maturidade_agente_salva("cerbero")
    assert salvo is not None
    assert salvo["nota_pct"] == res["nota_pct"]
    assert len(salvo["dimensoes"]) == 10

    hist = maturidade_agentes.historico_agente("cerbero")
    assert len(hist) >= 1


def test_rotas_http_maturidade_agentes(monkeypatch):
    """Endpoints públicos, admin (401 sem token / 200 com token), 404 para inválido e POST recalcular."""
    monkeypatch.setattr("gateway.procs.launchd_jobs", lambda: [])
    monkeypatch.setattr("gateway.demeter.coletar_saude", lambda: {"postgres_ativo": False, "bancos": [], "backup": {}})

    c = TestClient(main.app)

    # Admin protegido contra acesso anônimo
    assert c.get("/v1/admin/panteao/maturidade").status_code == 401
    assert c.get("/v1/admin/panteao/cerbero/maturidade").status_code == 401
    assert c.post("/v1/admin/panteao/maturidade/recalcular").status_code == 401

    # Rotas públicas
    r_pub = c.get("/v1/panteao/maturidade")
    assert r_pub.status_code == 200
    d_pub = r_pub.json()
    assert d_pub["total_agentes"] == 14
    assert d_pub["total_metricas_gateway"] == 1400

    r_ag = c.get("/v1/panteao/olimpo/maturidade")
    assert r_ag.status_code == 200
    d_ag = r_ag.json()
    assert d_ag["agente"] == "olimpo"
    assert d_ag["prefixo"] == "OLI"
    assert len(d_ag["metricas"]) == 100

    assert c.get("/v1/panteao/inexistente/maturidade").status_code == 404

    # Rotas admin autenticadas
    hdr = {"Authorization": "Bearer admin-test"}
    r_adm = c.get("/v1/admin/panteao/cerbero/maturidade", headers=hdr)
    assert r_adm.status_code == 200
    assert r_adm.json()["prefixo"] == "CER"
    assert len(r_adm.json()["metricas"]) == 100

    r_rec = c.post("/v1/admin/panteao/maturidade/recalcular", headers=hdr)
    assert r_rec.status_code == 200
    assert r_rec.json()["total_agentes"] == 14


def test_integracao_panteao_socrates_tempo_real_e_panel(monkeypatch):
    """Maturidade dos agentes integra Panteão, Sócrates (`agente:*:maturidade`), Tempo Real e `panel.html`."""
    monkeypatch.setattr("gateway.procs.snapshot", lambda *a, **k: {"running": {}, "items": [], "apps": []})
    monkeypatch.setattr("gateway.procs.launchd_jobs", lambda: [])
    monkeypatch.setattr("gateway.demeter.coletar_saude", lambda: {"postgres_ativo": False, "bancos": [], "backup": {}})

    now = time.time()
    db.execute(
        "INSERT OR REPLACE INTO agente_maturidade(agente, nivel_int, nivel_float, nota_pct, "
        "metricas_ok, total_metricas, dimensoes_json, metricas_json, alavancas_json, calculado_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "olimpo",
            2,
            2.1,
            45.0,
            45,
            100,
            '[{"id":"OL01","icone":"👑","nome":"Comando Master & APIs REST","nota_pct":40.0,"ok":4,"warn":0,"bad":6}]',
            "[]",
            '[{"codigo":"OLI-005","dimensao":"OL01","nome":"Comando","valor":"não","meta":"sim","como_subir":"Ajustar rota"}]',
            now,
        ),
    )
    db.execute(
        "INSERT OR REPLACE INTO agente_maturidade(agente, nivel_int, nivel_float, nota_pct, "
        "metricas_ok, total_metricas, dimensoes_json, metricas_json, alavancas_json, calculado_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "cerbero",
            4,
            4.2,
            84.0,
            84,
            100,
            '[{"id":"CE01","icone":"⚡","nome":"Vazão & Sucesso","nota_pct":84.0,"ok":8,"warn":0,"bad":2}]',
            "[]",
            "[]",
            now,
        ),
    )

    pan_min = {
        "agentes": [
            {
                "id": "cerbero",
                "nome": "Cérbero",
                "icone": "🐺",
                "parceiro_n2": "Hades",
                "ao_vivo": {},
                "slos": [],
                "nota_slos_pct": 100.0,
                "maturidade": maturidade_agentes.obter_maturidade_agente_salva("cerbero"),
            }
        ],
        "semideuses": [],
        "resumo_global": {
            "delegacoes_pendentes": 0,
            "maturidade_olimpo": maturidade_agentes.obter_maturidade_agente_salva("olimpo"),
        },
    }

    # Sócrates emite KPIs agente:olimpo:maturidade (RUIM) e agente:cerbero:maturidade (BOM)
    monkeypatch.setattr(socrates, "coletar_kpis_modelos_arsenal", lambda: [])
    foto = socrates.coletar_todos_kpis(pan=pan_min)
    mapa_kpis = {k["kpi_id"]: k for k in foto["kpis"]}
    assert "agente:olimpo:maturidade" in mapa_kpis
    assert mapa_kpis["agente:olimpo:maturidade"]["ok"] is False
    assert mapa_kpis["agente:olimpo:maturidade"]["veredito_obj"] == "RUIM"
    assert "OLI-005" in mapa_kpis["agente:olimpo:maturidade"]["pergunta_custom"]
    assert "agente:cerbero:maturidade" in mapa_kpis
    assert mapa_kpis["agente:cerbero:maturidade"]["ok"] is True

    # Tempo Real contém explicação e expõe agente_maturidade
    assert "agente_maturidade" in tempo_real.EXPLICACOES_METRICAS
    assert any(f[0] == "agente_maturidade_hist" for f in db.FKS)

    # Panteão batch read em agente_maturidade presente
    assert hasattr(panteao, "estado_completo_panteao")

    # UI em panel.html contém explorador das 1.400 métricas dos agentes
    html = Path("gateway/panel.html").read_text(encoding="utf-8")
    assert "/v1/admin/panteao/maturidade" in html
    assert "panFiltrarMetricas" in html
    assert "panMatTbl" in html
    assert "Recalcular 1.400 métricas" in html
