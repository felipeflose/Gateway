"""Testes do Motor de 100 Métricas Exclusivas do 💪 Hércules (HRC-001..HRC-100 · HC01–HC10)."""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from gateway import (
    config,
    db,
    hercules,
    hercules_metricas,
    hercules_perf_metricas,
    iolau,
    iris_metricas,
    main,
    maturidade_agentes,
    maturidade_semideuses,
    tartaro,
    tartaro_metricas,
)


def test_cem_metricas_exclusivas_hercules_e_zero_colisao(monkeypatch):
    monkeypatch.setattr("gateway.procs.launchd_jobs", lambda: [])
    monkeypatch.setattr("gateway.demeter.coletar_saude", lambda: {"postgres_ativo": False, "bancos": [], "backup": {}})

    hercules_metricas.limpar_cache()
    mat = hercules_metricas.calcular_maturidade_hercules(forcar=True)

    assert mat["agente"] == "hercules"
    assert mat["prefixo"] == "HRC"
    assert mat["total_metricas"] == 100
    assert mat["total_dimensoes"] == 10
    assert len(mat["metricas"]) == 100
    assert len(mat["dimensoes"]) == 10
    assert all(d["total"] == 10 for d in mat["dimensoes"])
    assert 0 <= mat["nivel_int"] <= 5
    assert 0.0 <= mat["nota_pct"] <= 100.0
    assert mat["duracao_ms"] < 5000.0

    codigos = [m["codigo"] for m in mat["metricas"]]
    ids = [m["id"] for m in mat["metricas"]]
    nomes = [m["nome"] for m in mat["metricas"]]
    dim_ids = [d["id"] for d in mat["dimensoes"]]

    assert codigos[0] == "HRC-001" and codigos[-1] == "HRC-100"
    assert dim_ids == [f"HC{i:02d}" for i in range(1, 11)]
    assert len(set(codigos)) == 100
    assert len(set(ids)) == 100
    assert len(set(nomes)) == 100
    assert all(m["o_que_e"] and m["por_que_importa"] and m["como_subir"] for m in mat["metricas"])

    # Zero colisão com todo o ecossistema (14 agentes + 5 semideuses + tártaro + íris = 2.700 métricas)
    outros_codigos: set[str] = set()
    outros_ids: set[str] = set()
    outros_nomes: set[str] = set()
    outros_dims: set[str] = set()

    for ag_id in maturidade_agentes.ORDEM_AGENTES_GW:
        ag = maturidade_agentes.calcular_maturidade_agente(ag_id, persistir=False)
        for d in ag["dimensoes"]:
            outros_dims.add(d["id"])
        for m in ag["metricas"]:
            outros_codigos.add(m["codigo"])
            outros_ids.add(m["id"])
            outros_nomes.add(m["nome"])

    for m in tartaro_metricas.calcular_metricas_tartaro(forcar=True, persistir=False)["metricas"]:
        outros_codigos.add(m["codigo"])
        outros_ids.add(m["id"])
        outros_nomes.add(m["nome"])
        outros_dims.add(m["dimensao"])

    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, '{}', 'active', 0, 0)", (app,))
    p_snap, d_snap = {"running": {}, "items": []}, {"postgres_ativo": False, "bancos": []}
    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        sr = maturidade_semideuses.calcular_maturidade_app(app, persistir=False, snap_procs=p_snap, snap_demeter=d_snap)
        for d in sr["dimensoes"]:
            outros_dims.add(d["id"])
        for m in sr["metricas"]:
            outros_codigos.add(m["codigo"])
            outros_ids.add(m["id"])
            outros_nomes.add(m["nome"])

    ir = iris_metricas.calcular_maturidade_iris(forcar=True, persistir=False)
    for d in ir["dimensoes"]:
        outros_dims.add(d["id"])
    for m in ir["metricas"]:
        outros_codigos.add(m["codigo"])
        outros_ids.add(m["id"])
        outros_nomes.add(m["nome"])

    assert not (set(codigos) & outros_codigos)
    assert not (set(ids) & outros_ids)
    assert not (set(nomes) & outros_nomes)
    assert not (set(dim_ids) & outros_dims)


def test_cem_metricas_performance_hercules_e_zero_colisao_2900():
    hercules_perf_metricas.limpar_cache()
    res = hercules_perf_metricas.calcular_performance_hercules(forcar=True)

    assert res["agente"] == "hercules_perf"
    assert res["prefixo"] == "HRP"
    assert res["total_metricas"] == 100
    assert len(res["metricas"]) == 100
    assert len(res["dimensoes"]) == 10
    assert res["duracao_ms"] < 5000.0
    assert [d["id"] for d in res["dimensoes"]] == [f"HP{i:02d}" for i in range(1, 11)]
    assert all(d["total"] == 10 for d in res["dimensoes"])

    codigos = [m["codigo"] for m in res["metricas"]]
    ids = [m["id"] for m in res["metricas"]]
    nomes = [m["nome"] for m in res["metricas"]]
    dim_ids = [d["id"] for d in res["dimensoes"]]
    assert codigos == [f"HRP-{i:03d}" for i in range(1, 101)]
    assert len(set(ids)) == 100
    assert len(set(nomes)) == 100

    outros_codigos: set[str] = set()
    outros_ids: set[str] = set()
    outros_nomes: set[str] = set()
    outros_dims: set[str] = set()

    for ag_id in maturidade_agentes.ORDEM_AGENTES_GW:
        ag = maturidade_agentes.calcular_maturidade_agente(ag_id, persistir=False)
        for d in ag["dimensoes"]:
            outros_dims.add(d["id"])
        for met in ag["metricas"]:
            outros_codigos.add(met["codigo"])
            outros_ids.add(met["id"])
            outros_nomes.add(met["nome"])

    t = tartaro_metricas.calcular_metricas_tartaro(forcar=True, persistir=False)
    for d in t["dimensoes"]:
        outros_dims.add(d["id"])
    for m in t["metricas"]:
        outros_codigos.add(m["codigo"])
        outros_ids.add(m["id"])
        outros_nomes.add(m["nome"])

    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, '{}', 'active', 0, 0)", (app,))
    p_snap, d_snap = {"running": {}, "items": []}, {"postgres_ativo": False, "bancos": []}
    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        sr = maturidade_semideuses.calcular_maturidade_app(app, persistir=False, snap_procs=p_snap, snap_demeter=d_snap)
        for d in sr["dimensoes"]:
            outros_dims.add(d["id"])
        for met in sr["metricas"]:
            outros_codigos.add(met["codigo"])
            outros_ids.add(met["id"])
            outros_nomes.add(met["nome"])

    ir = iris_metricas.calcular_maturidade_iris(forcar=True, persistir=False)
    for d in ir["dimensoes"]:
        outros_dims.add(d["id"])
    for m in ir["metricas"]:
        outros_codigos.add(m["codigo"])
        outros_ids.add(m["id"])
        outros_nomes.add(m["nome"])

    hm = hercules_metricas.calcular_maturidade_hercules(forcar=True, persistir=False)
    for d in hm["dimensoes"]:
        outros_dims.add(d["id"])
    for m in hm["metricas"]:
        outros_codigos.add(m["codigo"])
        outros_ids.add(m["id"])
        outros_nomes.add(m["nome"])

    assert not (set(codigos) & outros_codigos)
    assert not (set(ids) & outros_ids)
    assert not (set(nomes) & outros_nomes)
    assert not (set(dim_ids) & outros_dims)


def test_persistencia_filtros_e_dinamica_das_metricas():
    hercules._tabela()
    iolau._tabela()
    agora = time.time()

    for i in range(6):
        db.execute(
            "INSERT INTO hercules_trabalhos(trabalho_id, categoria, origem, agente, status, linhas, criado_em) "
            "VALUES(?, 'rede_http', 'panteao', 'socrates', 'aplicado', 30, ?)",
            (f"m{i}", agora - 600 * (i + 1)),
        )
    db.execute(
        "INSERT INTO iolau_acoes(iolau_id, tipo, status, criado_em, terminado_em) VALUES('ia1', 'higiene', 'limpo', ?, ?)",
        (agora - 60, agora - 50),
    )
    e = tartaro.registrar_erro(origem="hercules", agente="hercules", erro_bruto="erro antigo", capturar_infra=False)
    tartaro.resolver_erro(e["erro_id"], "resolvido")

    hercules_metricas.limpar_cache()
    hercules_perf_metricas.limpar_cache()
    mat = hercules_metricas.calcular_maturidade_hercules(forcar=True)
    perf_sem_conf = hercules_perf_metricas.calcular_performance_hercules(forcar=True)
    por_id = {m["id"]: m for m in mat["metricas"]}
    perf_sem_id = {m["id"]: m for m in perf_sem_conf["metricas"]}

    assert por_id["hc01_rodadas_24h"]["ok"] is True and por_id["hc01_rodadas_24h"]["valor"] == "6"
    assert por_id["hc01_uptime_recente"]["ok"] is True
    assert por_id["hc07_taxa_vitoria_conferidos"]["ok"] is False
    assert perf_sem_id["hp01_vencidos_total"]["ok"] is False
    assert por_id["hc08_iolau_acoes_registradas"]["ok"] is True
    assert por_id["hc08_erros_hercules_abertos"]["ok"] is True
    assert por_id["hc08_erros_hercules_resolvidos"]["ok"] is True
    assert por_id["hc09_rotas_painel"]["ok"] is True
    assert por_id["hc09_rotas_maturidade"]["ok"] is True
    assert mat["duracao_ms"] < 2000.0

    salvo = hercules_metricas.obter_maturidade_hercules_salva()
    assert salvo["nota_pct"] == mat["nota_pct"] and len(salvo["metricas"]) == 100
    assert len(hercules_metricas.historico_hercules(10)) >= 1

    so_hc08 = hercules_metricas.calcular_maturidade_hercules(dimensao="HC08")
    assert len(so_hc08["metricas"]) == 10 and all(m["dimensao"] == "HC08" for m in so_hc08["metricas"])

    so_ok = hercules_metricas.calcular_maturidade_hercules(status="ok")
    assert all(m["status"] == "ok" for m in so_ok["metricas"])


def test_performance_metricas_dinamica_real():
    hercules._tabela()
    iolau._tabela()
    agora = time.time()

    categorias = ["rede_http", "ssl_tls", "timeout", "json_parse", "dns"]
    for i in range(5):
        cat = categorias[i]
        db.execute(
            "INSERT INTO hercules_trabalhos("
            "trabalho_id, categoria, origem, agente, status, linhas, arquivos, "
            "criado_em, aplicado_em, avaliado_em, "
            "ocorr_antes, ocorr_depois, taxa_antes, global_antes, global_depois"
            ") VALUES(?, ?, 'gateway', 'zeus', 'vencido', ?, ?, ?, ?, ?, ?, 0, 1.0, 5.0, 1.0)",
            (f"pv{i}", cat, 20 + i, f'["gateway/{cat}.py", "tests/test_{cat}.py"]', agora - 3600 * (i + 2), agora - 3600 * (i + 2) + 120, agora - 600, 10 + i),
        )
        ev = tartaro.registrar_erro(
            origem="gateway",
            agente="zeus",
            erro_bruto=f"{cat}: falha {i}",
            capturar_infra=False,
        )
        db.execute(
            "UPDATE tartaro_erros SET categoria_erro = ?, status = 'resolvido', resolvido_em = ? WHERE erro_id = ?",
            (cat, agora - 500, ev["erro_id"]),
        )

    db.execute(
        "INSERT INTO hercules_trabalhos("
        "trabalho_id, categoria, origem, agente, status, linhas, arquivos, criado_em, aplicado_em, avaliado_em, ocorr_antes, ocorr_depois"
        ") VALUES('pp1', 'lock', 'gateway', 'zeus', 'parcial', 15, '[\"gateway/lock.py\", \"tests/test_lock.py\"]', ?, ?, ?, 6, 1)",
        (agora - 4000, agora - 3850, agora - 400),
    )

    hercules_perf_metricas.limpar_cache()
    perf = hercules_perf_metricas.calcular_performance_hercules(forcar=True)
    por_id = {m["id"]: m for m in perf["metricas"]}

    assert por_id["hp01_vencidos_total"]["ok"] is True
    assert por_id["hp01_taxa_vitoria_real"]["ok"] is True
    assert por_id["hp02_ocorr_poupadas_total"]["ok"] is True
    assert por_id["hp03_conv_aplicacao_global"]["ok"] is True
    assert por_id["hp05_saldo_24h"]["ok"] is True
    assert por_id["hp09_zero_reincidencia_vencidos"]["ok"] is True
    assert por_id["hp09_testes_adicionados"]["ok"] is True
    assert perf["duracao_ms"] < 2000.0

    salvo = hercules_perf_metricas.obter_performance_hercules_salva()
    assert salvo["nota_pct"] == perf["nota_pct"] and len(salvo["metricas"]) == 100
    assert len(hercules_perf_metricas.historico_performance_hercules(10)) >= 1

    so_hp03 = hercules_perf_metricas.calcular_performance_hercules(dimensao="HP03")
    assert len(so_hp03["metricas"]) == 10 and all(m["dimensao"] == "HP03" for m in so_hp03["metricas"])

    so_ok = hercules_perf_metricas.calcular_performance_hercules(status="ok")
    assert all(m["status"] == "ok" for m in so_ok["metricas"])


def test_rotas_maturidade_hercules():
    hercules_metricas.limpar_cache()
    hercules_perf_metricas.limpar_cache()
    c = TestClient(main.app)
    hdr = {"Authorization": f"Bearer {config.ADMIN_TOKEN}"}

    assert c.get("/v1/admin/hercules/maturidade").status_code == 401
    assert c.post("/v1/admin/hercules/maturidade/recalcular").status_code == 401
    assert c.get("/v1/admin/hercules/performance").status_code == 401
    assert c.post("/v1/admin/hercules/performance/recalcular").status_code == 401

    pub = c.get("/v1/hercules/maturidade")
    assert pub.status_code == 200
    dp = pub.json()
    assert dp["total_metricas"] == 100 and dp["prefixo"] == "HRC" and len(dp["historico"]) >= 1

    pub_perf = c.get("/v1/hercules/performance")
    assert pub_perf.status_code == 200
    dperf = pub_perf.json()
    assert dperf["total_metricas"] == 100 and dperf["prefixo"] == "HRP" and len(dperf["historico"]) >= 1

    adm = c.get("/v1/admin/hercules/maturidade?dimensao=HC05", headers=hdr)
    assert adm.status_code == 200
    assert len(adm.json()["metricas"]) == 10

    adm_perf = c.get("/v1/admin/hercules/performance?dimensao=HP01", headers=hdr)
    assert adm_perf.status_code == 200
    assert len(adm_perf.json()["metricas"]) == 10

    rec = c.post("/v1/admin/hercules/maturidade/recalcular", headers=hdr)
    assert rec.status_code == 200
    rjson = rec.json()
    assert rjson["total_metricas"] == 100
    assert rjson["performance"]["total_metricas"] == 100 and rjson["performance"]["prefixo"] == "HRP"

    rec_perf = c.post("/v1/admin/hercules/performance/recalcular", headers=hdr)
    assert rec_perf.status_code == 200
    assert rec_perf.json()["total_metricas"] == 100 and rec_perf.json()["prefixo"] == "HRP"
