"""Testes do Motor Superior Ω Ômega (0-100%), Grafo Ponderado, Complementares (500 métricas) e Auto-Entrada."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from gateway import (
    ai_queue,
    config,
    db,
    main,
    omega,
    registry,
    socrates,
    tempo_real,
)
from gateway.maturidade_agentes.complementares import AVALIADORES_COMPLEMENTARES
from tests.conftest import manifest


def _mock_infra(monkeypatch):
    monkeypatch.setattr("gateway.procs.launchd_jobs", lambda: [])
    monkeypatch.setattr("gateway.demeter.coletar_saude", lambda: {"postgres_ativo": False, "bancos": [], "backup": {}})
    monkeypatch.setattr("gateway.egide.coletar_saude", lambda: {"postura_pct": 100.0, "segredos_ativos": 0, "portas_publicas": 0, "criticas_altas": 0})
    monkeypatch.setattr("gateway.hestia.coletar_saude", lambda: {"ssd_livre_gb": 50.0, "livre_gb": 50.0})
    monkeypatch.setattr("gateway.macmem.estado", lambda max_age_s=0.0: {"nivel": 1, "livre_gb": 6.0, "swap_gb": 0.2, "total_gb": 16.0})
    monkeypatch.setattr(ai_queue.AIQueue, "ollama_up", lambda self: False)
    monkeypatch.setattr(ai_queue.AIQueue, "installed_models", lambda self: [])
    monkeypatch.setattr(ai_queue.AIQueue, "loaded_models", lambda self: [])
    omega.limpar_cache()
    omega._REGISTRO_MEMORIA.clear()


def test_todos_agentes_minimo_100_metricas_e_zero_colisoes(monkeypatch):
    """Todos os agentes, complementares, Semideuses e Tártaro somam >=3.300 métricas únicas em Ω Ômega."""
    _mock_infra(monkeypatch)
    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, '{}', 'active', 0, 0)", (app,))

    # 1. Valida diretamente os 5 novos motores complementares
    for ag, fn in AVALIADORES_COMPLEMENTARES.items():
        r = fn(persistir=True)
        assert r["total_metricas"] == 100, ag
        assert len(r["metricas"]) == 100, ag
        assert len(r["dimensoes"]) == 10, ag
        assert 0.0 <= r["nota_pct"] <= 100.0

    # 2. Executa cálculo global unificado Ω Ômega com todas as métricas
    snap = omega.calcular_omega(forcar=True, persistir=True, incluir_detalhe_metricas=True)
    assert snap["total_entidades"] >= 28
    assert snap["total_metricas"] >= 3300
    assert snap["todas_com_minimo_100"] is True
    assert snap["auditoria_conformidade"]["conforme"] is True
    assert 0.0 <= snap["omega_pct"] <= 100.0
    assert 0 <= snap["nivel_int"] <= 5
    assert abs(snap["soma_pesos_pct"] - 100.0) < 0.05

    ids: list[str] = []
    cods: list[str] = []
    nomes: list[str] = []
    dim_ids: list[str] = []
    soma_metricas_omega = 0.0

    for item in snap["ranking"]:
        mets = item["metricas"]
        dims = item["dimensoes"]
        assert len(mets) >= 100, f"{item['id']} tem apenas {len(mets)} métricas"
        assert len(dims) >= 10, f"{item['id']} tem apenas {len(dims)} dimensões"
        for m in mets:
            ids.append(m["id"])
            cods.append(m["codigo"])
            nomes.append(m["nome"])
            assert m["peso_global_pct"] > 0
            soma_metricas_omega += float(m["pontos"]) * float(m["peso_global_pct"])
        for d in dims:
            dim_ids.append(d["id"])

    n = len(ids)
    assert n == snap["total_metricas"]
    assert len(set(ids)) == n
    assert len(set(cods)) == n
    dups = {}
    for item in snap["ranking"]:
        for m in item["metricas"]:
            dups.setdefault(m["nome"], []).append((item["id"], m["codigo"]))
    colisoes = {k: v for k, v in dups.items() if len(v) > 1}
    assert not colisoes, f"Colisões de nomes: {colisoes}"
    assert len(set(dim_ids)) == len(dim_ids)
    # A soma ponderada individual das >=3.300 métricas bate com Ω Ômega!
    assert abs(soma_metricas_omega - snap["omega_pct"]) < 0.5


def test_grafo_amarracoes_e_tamanho_no_proporcional_ao_peso(monkeypatch):
    """O grafo amarra todas as entidades a pilares e Ômega com raio estritamente proporcional ao peso."""
    _mock_infra(monkeypatch)
    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, '{}', 'active', 0, 0)", (app,))

    snap = omega.calcular_omega(forcar=True, persistir=False)
    grafo = snap["grafo"]
    nos = {n["id"]: n for n in grafo["nos"]}
    assert "omega" in nos
    pilares = [n for n in grafo["nos"] if n["tipo"] == "pilar"]
    entidades = [n for n in grafo["nos"] if n["tipo"] == "agente"]
    assert len(pilares) == 5
    assert len(entidades) >= 28

    # Tamanho visual (raio) é estritamente monotônico com o peso no Ômega
    for a in entidades:
        for b in entidades:
            if a["peso_global_pct"] > b["peso_global_pct"] + 0.02:
                assert a["raio"] > b["raio"], f"{a['id']} ({a['peso_global_pct']}%) vs {b['id']} ({b['peso_global_pct']}%)"

    # Nenhuma entidade fica solta (todas ligam ao pilar e há amarrações cruzadas)
    arestas = grafo["arestas"]
    origens = {a["de"] for a in arestas}
    for e in entidades:
        assert e["id"] in origens
    tipos = {a["tipo"] for a in arestas}
    assert {"compoe", "cobra", "alimenta", "depende", "socorre", "escala"} <= tipos


def test_auto_onboarding_novo_agente_nova_app_e_trava_minimo(monkeypatch):
    """Qualquer app ou agente novo entra automaticamente em Ω Ômega com >=100 métricas e amarrações."""
    _mock_infra(monkeypatch)
    base = omega.calcular_omega(forcar=True, persistir=True)
    qtd_base = base["total_entidades"]
    met_base = base["total_metricas"]

    # 1. Cria nova app pelo registro oficial -> entra como Semideus em Ω Ômega automaticamente
    registry.register(manifest("app_futura_omega"))

    # 2. Registra novo agente autônomo -> entra automaticamente com baseline >= 100 métricas
    omega.registrar_agente(
        "apolo_guardiao",
        nome="Apolo Sol",
        icone="☀️",
        pilar="autocura_governanca",
        criticidade=5.0,
        dependencias=["olimpo", "socrates", "hermes"],
    )

    # 3. Registra agente com avaliador incompleto (< 100) -> Ômega completa até 100 e sinaliza violação
    omega.registrar_agente(
        "agente_incompleto",
        nome="Incompleto",
        criticidade=3.0,
        avaliador=lambda ent: {
            "prefixo": "INC",
            "nota_pct": 100.0,
            "dimensoes": [{"id": "IN01", "icone": "🧪", "nome": "Parcial", "total": 5, "ok": 5, "warn": 0, "bad": 0, "nota_pct": 100.0}],
            "metricas": [
                {"id": f"inc_{i}", "codigo": f"INC-{i:03d}", "dimensao": "IN01", "nome": f"Parcial {i}",
                 "valor": "ok", "meta": "ok", "ok": True, "pontos": 1.0, "status": "ok", "nivel_exigido": 2,
                 "o_que_e": "t", "por_que_importa": "t", "como_subir": "t"}
                for i in range(1, 6)
            ],
        },
    )

    depois = omega.calcular_omega(forcar=True, persistir=True, incluir_detalhe_metricas=True)
    assert depois["total_entidades"] == qtd_base + 3
    assert depois["total_metricas"] == met_base + 300
    assert abs(depois["soma_pesos_pct"] - 100.0) < 0.05

    por_id = {r["id"]: r for r in depois["ranking"]}
    assert por_id["app_futura_omega"]["total_metricas"] == 100
    assert por_id["apolo_guardiao"]["total_metricas"] == 100
    assert por_id["apolo_guardiao"]["conforme_100"] is True
    assert len(por_id["agente_incompleto"]["metricas"]) == 100
    assert por_id["agente_incompleto"]["conforme_100"] is False
    assert any(v["entidade"] == "agente_incompleto" for v in depois["auditoria_conformidade"]["violacoes"])

    # Amarrações automáticas conectaram o novo agente no grafo
    arestas_apolo = [a for a in depois["grafo"]["arestas"] if a["de"] == "apolo_guardiao"]
    destinos = {a["para"] for a in arestas_apolo}
    assert {"pilar:autocura_governanca", "olimpo", "socrates", "hermes"} <= destinos


def test_rotas_http_socrates_tempo_real_e_ui_omega(monkeypatch):
    """Valida banco (PKS/FKS), rotas HTTP /v1/omega*, Sócrates, Tempo Real e UI em panel.html."""
    _mock_infra(monkeypatch)
    assert "omega_maturidade" in db.PKS
    assert "omega_maturidade_hist" in db.PKS
    assert "omega_agentes_registro" in db.PKS
    assert any(f[0] == "omega_maturidade_hist" and f[2] == "omega_maturidade" for f in db.FKS)

    c = TestClient(main.app)
    hdr = {"Authorization": f"Bearer {config.ADMIN_TOKEN}"}

    r_redir = c.get("/omega", follow_redirects=False)
    assert r_redir.status_code == 307 and r_redir.headers["location"] == "/#omega"

    assert c.get("/v1/admin/omega").status_code == 401
    assert c.post("/v1/admin/omega/recalcular").status_code == 401
    assert c.post("/v1/admin/omega/agentes", json={"id": "x"}).status_code == 401

    r_rec = c.post("/v1/admin/omega/recalcular", headers=hdr)
    assert r_rec.status_code == 200
    d_rec = r_rec.json()
    assert d_rec["total_metricas"] >= 2800
    assert d_rec["todas_com_minimo_100"] is True
    assert len(d_rec["historico"]) >= 1

    r_pub = c.get("/v1/omega")
    assert r_pub.status_code == 200
    r_gr = c.get("/v1/omega/grafo")
    assert r_gr.status_code == 200 and r_gr.json()["grafo"]["total_nos"] >= 34
    r_det = c.get("/v1/omega/agente/cura")
    assert r_det.status_code == 200 and len(r_det.json()["entidade"]["metricas"]) == 100
    assert c.get("/v1/omega/agente/nao_existe_999").status_code == 404

    r_novo = c.post(
        "/v1/admin/omega/agentes",
        headers=hdr,
        json={"id": "hefesto_api", "nome": "Hefesto Forja", "icone": "⚒️", "criticidade": 6.0},
    )
    assert r_novo.status_code == 200
    dn = r_novo.json()
    assert dn["ok"] is True
    assert dn["entidade"]["total_metricas"] == 100
    assert dn["todas_com_minimo_100"] is True

    # Sócrates monitora Ômega e os novos agentes
    monkeypatch.setattr(socrates, "coletar_kpis_modelos_arsenal", lambda: [])
    foto = socrates.coletar_todos_kpis(pan={"agentes": [], "semideuses": [], "resumo_global": {}})
    kpis = {k["kpi_id"]: k for k in foto["kpis"]}
    assert "omega:global:maturidade" in kpis
    for ag in ("hercules", "hercules_perf", "cura", "iolau", "zeus", "conselho_n2", "oraculo_n3"):
        assert f"agente:{ag}:maturidade" in kpis

    # Tempo Real e Painel HTML/JS presentes
    assert "omega_maturidade" in tempo_real.EXPLICACOES_METRICAS
    html = Path("gateway/panel.html").read_text(encoding="utf-8")
    assert "VIEW_OMEGA" in html and "/static/omega_painel.js" in html
    js_txt = Path("gateway/static/omega_painel.js").read_text(encoding="utf-8")
    for trecho in ("/v1/admin/omega/grafo-metricas", "renderSvgGrafoMetricas", "metricas_global", "metricas_entidade"):
        assert trecho in js_txt


def test_grafo_pelas_metricas_global_e_por_entidade(monkeypatch):
    """Grafo pelas métricas liga métricas reais entre agentes/Semideuses com raio proporcional ao peso."""
    _mock_infra(monkeypatch)
    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, '{}', 'active', 0, 0)", (app,))

    # 1. Grafo global pelas métricas (inclui Ômega, hubs de agentes/Semideuses, métricas individuais e cruzamentos)
    gm = omega.grafo_metricas(limite=120, forcar=True)
    assert gm["escopo"] == "global"
    assert gm["total_metricas_visiveis"] == 120
    assert gm["total_amarracoes_cruzadas"] >= 10
    met_nos = [n for n in gm["nos"] if n["tipo"] == "metrica"]
    ag_nos = {n["id"] for n in gm["nos"] if n["tipo"] == "agente"}
    assert len(met_nos) == 120
    assert {"cerbero", "atlas", "falador", "tartaro"} <= ag_nos
    # Raio dos nós de métrica acompanha monotonicamente o peso global em Ω Ômega
    for a in met_nos:
        for b in met_nos:
            if a["peso_global_pct"] > b["peso_global_pct"] * 1.15:
                assert a["raio"] > b["raio"]
    # Há amarrações diretas entre métricas distintas de entidades diferentes
    cruz_m = [a for a in gm["arestas"] if a["tipo"] != "compoe"]
    assert cruz_m and all(a["de"].startswith("met:") and a["para"].startswith("met:") for a in cruz_m)

    # 2. Grafo focado por entidade (ex.: Semideus Orfeu / falador e Guardião cerbero) mostra 100 métricas + externas
    gm_fal = omega.grafo_metricas(entidade_id="falador", limite=120)
    assert gm_fal["escopo"] == "entidade"
    mets_fal_int = [n for n in gm_fal["nos"] if n["tipo"] == "metrica" and not n.get("externa")]
    mets_fal_ext = [n for n in gm_fal["nos"] if n["tipo"] == "metrica" and n.get("externa")]
    dims_fal = [n for n in gm_fal["nos"] if n["tipo"] == "dimensao"]
    assert len(mets_fal_int) == 100
    assert len(dims_fal) == 10
    assert len(mets_fal_ext) >= 1

    # Filtro por dimensão e por status falhando/verdes
    gm_ce01 = omega.grafo_metricas(entidade_id="cerbero", dimensao="CE01", limite=120)
    assert len([n for n in gm_ce01["nos"] if n["tipo"] == "metrica" and not n.get("externa")]) == 10
    gm_ok = omega.grafo_metricas(entidade_id="cerbero", filtro="verdes", limite=120)
    assert all(n["ok"] for n in gm_ok["nos"] if n["tipo"] == "metrica" and not n.get("externa"))

    # 3. Rotas HTTP públicas e admin
    c = TestClient(main.app)
    hdr = {"Authorization": f"Bearer {config.ADMIN_TOKEN}"}
    assert c.get("/v1/admin/omega/grafo-metricas").status_code == 401
    r_pub = c.get("/v1/omega/grafo-metricas?limite=90")
    assert r_pub.status_code == 200 and r_pub.json()["total_metricas_visiveis"] == 90
    r_ent = c.get("/v1/admin/omega/grafo-metricas?entidade_id=cerbero&limite=120", headers=hdr)
    assert r_ent.status_code == 200 and len([n for n in r_ent.json()["nos"] if n["tipo"] == "metrica" and not n.get("externa")]) == 100
    assert c.get("/v1/omega/grafo-metricas?entidade_id=nao_existe_xyz").status_code == 404


def test_nemesis_auditoria_metricas_ast_limpo_e_contradicoes(monkeypatch):
    """Nêmesis verifica 0 hardcoded_true nos 16 módulos e flagra falsos verdes/contradições ao vivo."""
    import time as _t
    from gateway import nemesis

    _mock_infra(monkeypatch)
    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, '{}', 'active', 0, 0)", (app,))

    # 1. Prova estática AST nos 16 arquivos de métricas: zero `ok=True` literal / `or True`
    hits = nemesis.mapear_verificacoes_estaticas()
    unicos = {(x["arquivo"], x["linha"], x["motivo"]) for x in hits.values()}
    assert unicos == set(), f"Ainda existem bypasses AST: {sorted(unicos)[:10]}"

    # 2. Auditoria independente detecta falsos verdes injetados (0/0, rota inexistente, OM com lacuna, erro 500)
    db.execute(
        "INSERT INTO audit_events(ts, module, action, status, error) VALUES(?, 'http', 'GET /v1/x', 'error', 'HTTP 500')",
        (_t.time(),),
    )
    snap_sint = {
        "nivel_int": 4,
        "nivel_float": 4.0,
        "omega_pct": 80.0,
        "total_entidades": 2,
        "total_metricas": 5,
        "metricas_ok": 4,
        "entidades_conformes_100": 2,
        "ranking": [
            {
                "id": "mnemosine",
                "nome": "Mnemosine",
                "metricas": [
                    {"codigo": "MNE-T1", "id": "mne_sem_ev", "nome": "Taxa fantasma", "valor": "100.0% (0/0)", "meta": ">= 75%", "ok": True, "status": "ok"},
                    {"codigo": "MNE-T2", "id": "mne_tabs", "nome": "Tabelas PG no OpenMetadata", "valor": "100%", "meta": "5 bancos", "ok": True, "status": "ok"},
                ],
            },
            {
                "id": "nemesis",
                "nome": "Nêmesis",
                "metricas": [
                    {"codigo": "NEM-T1", "id": "nem_500", "nome": "Zero erro interno HTTP 500", "valor": "0", "meta": "= 0", "ok": True, "status": "ok"},
                    {"codigo": "NEM-T2", "id": "nem_rota_fake", "nome": "Rota `/v1/nao_existe_nemesis_999` ativa", "valor": "sim", "meta": "sim", "ok": True, "status": "ok"},
                    {"codigo": "NEM-T3", "id": "nem_falso_vermelho", "nome": "Rota `/v1/omega` ativa", "valor": "não", "meta": "sim", "ok": False, "status": "bad"},
                ],
            },
        ],
    }
    aud = nemesis.auditar_metricas(
        omega_snap=snap_sint,
        aud_om={"om_online": True, "tudo_no_catalogo": False, "bancos_faltantes": ["falador_db"], "tabelas_faltantes": ["falador_db.itens"], "apps_faltantes": [], "glossario_omega_ok": False},
        rotas={"/v1/omega"},
        persistir=True,
    )
    assert aud["total_metricas"] == 5
    assert aud["falsos_verdes"] == 4
    assert aud["sem_evidencia"] == 1
    assert aud["contradicoes"] == 3
    assert aud["falsos_vermelhos"] == 1
    cats = {(s["codigo"], s["categoria_falha"]) for s in aud["suspeitas"]}
    assert {
        ("MNE-T1", "sem_evidencia"),
        ("MNE-T2", "contradicao_catalogo"),
        ("NEM-T1", "contradicao_runtime"),
        ("NEM-T2", "rota_inexistente"),
        ("NEM-T3", "falso_vermelho_rota"),
    } <= cats

    # Persistência PG/SQLite e FKs + 5o SLO da Nêmesis
    assert "nemesis_auditoria_metricas" in db.PKS
    assert "nemesis_auditoria_itens" in db.PKS
    assert any(f[0] == "nemesis_auditoria_itens" and f[2] == "nemesis_auditoria_metricas" for f in db.FKS)
    salva = nemesis.obter_auditoria_metricas_salva()
    assert salva is not None and len(salva["suspeitas"]) == 5
    slos_n = {s["id"]: s for s in nemesis.slos_agente(auditoria_metricas=salva)["slos"]}
    assert "confiabilidade_metricas" in slos_n and slos_n["confiabilidade_metricas"]["ok"] is False

    # 3. Sócrates cobra quando Nêmesis aponta falso verde e rotas HTTP funcionam
    monkeypatch.setattr(socrates, "coletar_kpis_modelos_arsenal", lambda: [])
    foto = socrates.coletar_todos_kpis(pan={"agentes": [], "semideuses": [], "resumo_global": {}})
    k_nem = next((k for k in foto["kpis"] if k["kpi_id"] == "nemesis:auditoria_metricas"), None)
    assert k_nem is not None and k_nem["ok"] is False

    c = TestClient(main.app)
    hdr = {"Authorization": f"Bearer {config.ADMIN_TOKEN}"}
    assert c.get("/v1/admin/nemesis/auditoria-metricas").status_code == 401
    assert c.post("/v1/admin/nemesis/auditar-metricas").status_code == 401
    assert c.get("/v1/nemesis/auditoria-metricas").status_code == 200
    assert c.get("/v1/admin/nemesis/auditoria-metricas", headers=hdr).status_code == 200

    # Dispara auditoria real completa via POST /v1/admin/nemesis/auditar-metricas
    r_post = c.post("/v1/admin/nemesis/auditar-metricas?recalcular_omega=true", headers=hdr)
    assert r_post.status_code == 200, r_post.text
    dp = r_post.json()
    assert dp["ok"] is True
    assert dp["hardcoded_true"] == 0
    assert dp["total_metricas"] >= 3300

    # Tempo Real + panel.html + omega_painel.js contêm os novos painéis
    assert "confiabilidade_metricas" in tempo_real.EXPLICACOES_METRICAS
    assert "cobertura_tabelas_om" in tempo_real.EXPLICACOES_METRICAS
    html = Path("gateway/panel.html").read_text(encoding="utf-8")
    assert "/v1/admin/nemesis/auditar-metricas" in html
    assert "/v1/admin/mnemosine/sincronizar-tudo" in html
    js_txt = Path("gateway/static/omega_painel.js").read_text(encoding="utf-8")
    assert "/v1/admin/nemesis/auditoria-metricas" in js_txt


def test_nemesis_conferir_tartaro_ignora_sem_erro_id(monkeypatch):
    """Itens ignorados por `tartaro.registrar_erro()` (sem `erro_id`) não abortam recuperação dos demais."""
    import time
    from gateway import db, nemesis, tartaro

    now = time.time()
    db.execute(
        "INSERT INTO audit_events(ts, module, action, status, error) VALUES(?, 'http', 'POST /v1/x', 'error', 'HTTP 500 boom')",
        (now - 60,),
    )
    chamadas = []

    def _fake_registrar(**kw):
        chamadas.append(kw.get("erro_bruto"))
        if len(chamadas) == 1:
            return {"ok": True, "ignorado": True, "categoria_erro": "gateway_reinicio"}
        return {"ok": True, "erro_id": "err_fake_1"}

    db.execute(
        "INSERT INTO audit_events(ts, module, action, status, error) VALUES(?, 'core', 'gateway_reinicio', 'error', 'Gateway reiniciado rotina')",
        (now - 30,),
    )
    monkeypatch.setattr(tartaro, "registrar_erro", _fake_registrar)
    n = nemesis.conferir_tartaro(agora=now)
    assert len(chamadas) == 2
    assert n == 1


