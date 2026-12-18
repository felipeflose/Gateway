"""Testes completos do 🌋 Tártaro (ex-Quarentena), 700 Métricas de Erro, Dossiê das LLMs e Enxoval N1 -> N2 (agy) -> N3 (claude-code)."""
from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gateway import (
    ai_queue,
    arsenal,
    atlas,
    db,
    enxoval,
    main,
    maturidade_agentes,
    maturidade_semideuses,
    playbooks,
    prometeu,
    registry,
    tartaro,
    tartaro_metricas,
)
from tests.conftest import manifest

ADMIN_HDR = {"Authorization": "Bearer admin-test"}


def test_tartaro_700_metricas_unicas_e_zero_colisao_com_ecossistema(monkeypatch):
    """Tártaro gera exatas 700 métricas (7 domínios x 10 dimensões x 10), 0 colisões com 1400+500 = 2.600 únicas."""
    monkeypatch.setattr("gateway.procs.launchd_jobs", lambda: [])
    monkeypatch.setattr("gateway.demeter.coletar_saude", lambda: {"postgres_ativo": False, "bancos": [], "backup": {}})
    monkeypatch.setattr("gateway.egide.coletar_saude", lambda: {"postura_pct": 100.0, "portas_publicas": 0, "criticas": 0})
    monkeypatch.setattr("gateway.hestia.coletar_saude", lambda: {"livre_gb": 50.0, "uso_pct": 50.0})

    playbooks.sincronizar_enxoval_playbooks()
    tartaro.gerar_documento_tartaro_llms()
    tartaro_metricas.limpar_cache()

    res = tartaro_metricas.calcular_metricas_tartaro(forcar=True, incluir_metricas=True)
    assert res["total_metricas"] == 700
    assert res["total_dimensoes"] == 70
    assert res["total_dominios"] == 7
    assert len(res["metricas"]) == 700
    assert len(res["dimensoes"]) == 70
    assert len(res["dominios"]) == 7

    t_ids = [m["id"] for m in res["metricas"]]
    t_cods = [m["codigo"] for m in res["metricas"]]
    t_nomes = [m["nome"] for m in res["metricas"]]
    t_dids = [d["id"] for d in res["dimensoes"]]
    t_dnomes = [d["nome"] for d in res["dimensoes"]]

    for m in res["metricas"]:
        assert m["o_que_e"] and m["por_que_importa"] and m["como_subir"]
        assert m["codigo"].startswith("TAR-")

    assert len(set(t_ids)) == 700
    assert len(set(t_cods)) == 700
    assert len(set(t_nomes)) == 700
    assert len(set(t_dids)) == 70
    assert len(set(t_dnomes)) == 70

    # Valida zero colisão no ecossistema inteiro: 1.400 (agentes) + 500 (semideuses) + 700 (Tártaro) = 2.600 únicas
    rank = maturidade_agentes.ranking_agentes(forcar=True, incluir_metricas=True)
    ag_ids, ag_cods, ag_nomes, ag_dids = [], [], [], []
    for item in rank["ranking"]:
        ag_ids.extend(m["id"] for m in item["metricas"])
        ag_cods.extend(m["codigo"] for m in item["metricas"])
        ag_nomes.extend(m["nome"] for m in item["metricas"])
        ag_dids.extend(d["id"] for d in item["dimensoes"])

    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, '{}', 'active', 0, 0)", (app,))
    p_snap = {"running": {}, "items": []}
    d_snap = {"postgres_ativo": False, "bancos": []}
    s_ids, s_cods, s_nomes, s_dids = [], [], [], []
    for app in ("falador", "investigador", "obsidian-graph", "pilulas", "gateway"):
        sr = maturidade_semideuses.calcular_maturidade_app(app, forcar=True, snap_procs=p_snap, snap_demeter=d_snap)
        s_ids.extend(m["id"] for m in sr["metricas"])
        s_cods.extend(m["codigo"] for m in sr["metricas"])
        s_nomes.extend(m["nome"] for m in sr["metricas"])
        s_dids.extend(d["id"] for d in sr["dimensoes"])

    assert len(set(t_ids + ag_ids + s_ids)) == 2600
    assert len(set(t_cods + ag_cods + s_cods)) == 2600
    assert len(set(t_nomes + ag_nomes + s_nomes)) == 2600
    assert len(set(t_dids + ag_dids + s_dids)) == 260


def test_tartaro_captura_classifica_e_fks():
    """Registra erros completos, classifica causas, bana modelo no Tártaro e integra com ai_queue e FKs."""
    for t in ("tartaro_erros", "tartaro_modelos", "tartaro_maturidade", "tartaro_maturidade_hist", "n3_escalonamentos"):
        assert t in db.PKS
    assert any(f[0] == "tartaro_erros" and f[2] == "modelos" for f in db.FKS)
    assert any(f[0] == "n3_escalonamentos" and f[2] == "atlas_delegacoes" for f in db.FKS)

    registry.register(manifest("falador", ai={"providers": ["ollama"], "models": ["d1-omni:600m", "qwen2.5-coder:14b", "qwen2.5:7b"], "priority": 3}))
    reg = tartaro.registrar_erro(
        origem="ai_queue",
        agente="atlas",
        app="falador",
        modelo="qwen2.5-coder:14b",
        acao_origem="atlas:diag",
        erro_bruto="Ollama 500 [qwen2.5-coder:14b]: timed out waiting for llama-server to start",
        num_ctx=8192,
        duracao_s=360.2,
    )
    assert reg["ok"] is True
    assert reg["categoria_erro"] == "timeout"
    assert reg["agente"] == "atlas"
    assert reg["modelo"] == "qwen2.5-coder:14b"

    # Mesma janela deduplica incrementando ocorrencias
    reg2 = tartaro.registrar_erro(
        origem="ai_queue",
        agente="atlas",
        app="falador",
        modelo="qwen2.5-coder:14b",
        acao_origem="atlas:diag",
        erro_bruto="Ollama 500 [qwen2.5-coder:14b]: timed out waiting for llama-server to start",
    )
    assert reg2["erro_id"] == reg["erro_id"]
    assert reg2["ocorrencias"] == 2

    # Hook em ai_queue quando uma tarefa falha
    import httpx
    def _fake_ollama(req: httpx.Request):
        p = req.url.path
        if p == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "d1-omni:600m", "size": 10**9}]})
        if p == "/api/ps":
            return httpx.Response(200, json={"models": []})
        if p == "/api/show":
            return httpx.Response(200, json={"model_info": {"context_length": 4096}})
        if p in ("/api/generate", "/api/chat"):
            return httpx.Response(400, json={"error": '"d1-omni:600m" does not support chat'})
        return httpx.Response(200, json={})

    q = ai_queue.AIQueue(ollama_url="http://ollama.test", start_worker=False)
    q._http = httpx.Client(transport=httpx.MockTransport(_fake_ollama))
    q._start_worker()
    t = q.submit(
        registry.get("falador"),
        kind="chat",
        model="d1-omni:600m",
        payload={"messages": [{"role": "user", "content": "oi"}], "options": {"num_ctx": 2048}},
        category="ficha_tecnica",
        caller="prometeu",
    )
    with pytest.raises(Exception):
        t.future.result(timeout=5)
    time.sleep(0.05)

    erros_ficha = tartaro.listar_erros(modelo="d1-omni:600m")
    assert len(erros_ficha) >= 1
    assert erros_ficha[0]["agente"] == "prometeu"
    assert erros_ficha[0]["categoria_erro"] == "modelo_incompativel_400"

    # Banimento no Tártaro + backfill histórico
    tartaro.banir_modelo("qwen2.5-coder:14b", motivo="3 timeouts em 24h", categoria_principal="timeout", agente_afetado="atlas", timeouts_24h=3)
    assert len(tartaro.modelos_no_tartaro()) == 1
    sync = tartaro.sincronizar_historico()
    assert sync["ok"] is True


def test_contexto_llms_injetado_em_preparar_combate():
    """Dossiê vivo das LLMs e erros conhecidos é injetado automaticamente nos agentes sem duplicar."""
    tartaro.registrar_erro(
        origem="ai_queue",
        agente="atlas",
        modelo="phi4:14b",
        erro_bruto="timed out",
        acao_origem="atlas:diag",
    )
    tartaro.banir_modelo("phi4:14b", motivo="timeouts recorrentes", categoria_principal="timeout", agente_afetado="atlas", timeouts_24h=4)

    dossie = tartaro.dossie_llms(dias=30)
    assert dossie["total_modelos_com_erro"] >= 1
    assert any(m["model"] == "phi4:14b" for m in dossie["modelos"])

    bloco = tartaro.contexto_llms_para_agente("atlas", modelo_atual="phi4:14b", max_chars=900)
    assert len(bloco) <= 900
    assert "phi4:14b" in bloco
    assert "claude-code" in bloco

    _, prompt_enr, _, meta = prometeu.preparar_combate("atlas", "Analise esta falha.")
    assert meta["tartaro_injetado"] is True
    assert "[DOSSIÊ DO 🌋 TÁRTARO" in prompt_enr
    # Idempotente se já injetado
    _, prompt_2, _, meta_2 = prometeu.preparar_combate("atlas", prompt_enr)
    assert meta_2["tartaro_injetado"] is False
    assert prompt_2.count("[DOSSIÊ DO 🌋 TÁRTARO") == 1


def test_tartaro_substitui_quarentena_com_compatibilidade():
    """Prometeu e Arsenal usam Tártaro mantendo compatibilidade com consumidores legados."""
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    db.garantir_modelo("qwen2.5-coder:14b")
    db.garantir_modelo("qwen2.5-coder:7b")
    now = time.time()
    for i in range(3):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, duration_s, error) "
            "VALUES(?, 'admin', 'atlas', 'diag', 'qwen2.5-coder:14b', 'generate', 0, 'failed', ?, 300.0, 'timed out')",
            (f"qt_{i}", now - 60 - i * 10),
        )
    s = prometeu.coletar_saude(agora=now, instalados_override=["qwen2.5-coder:14b", "qwen2.5-coder:7b"])
    assert s["modelos_tartaro"] == 1
    assert s["modelos_quarentena"] == 1
    assert s["tartaro"][0]["no_tartaro"] is True

    inv = arsenal.inventario_arsenal(instalados=["qwen2.5-coder:14b", "qwen2.5-coder:7b"], titular="qwen2.5-coder:7b", tartaro=["qwen2.5-coder:14b"])
    assert inv["armas_instaladas"][0]["no_tartaro"] is True
    assert inv["armas_instaladas"][0]["em_quarentena"] is True


def test_enxoval_completo_e_bloqueio_n1_para_n3():
    """Enxoval cobre os 14 agentes + 5 semideuses + N2(agy) + N3(claude-code); só N2(agy) escala para N3."""
    res = enxoval.resumo_enxoval()
    assert res["total_agentes"] == 21
    n1s = [a for a in res["agentes"] if a["nivel"] == "N1"]
    assert len(n1s) == 19  # 1 master + 13 guardiões + 5 semideuses
    assert all(a["executor_n2"] == "agy" and a["pode_escalar_n3"] is False for a in n1s)
    assert enxoval.ficha_agente("conselho_n2")["pode_escalar_n3"] is True
    assert enxoval.ficha_agente("oraculo_n3")["executor"] == "claude-code"

    # Cria delegação válida no N2
    d = atlas.criar_delegacao(alvo="atlas:teste_n3", titulo="Bug arquitetural", acao_pedida="Investigar deadlock", origem="atlas")
    did = d["delegacao_id"]

    # N1 tentando pular para N3 -> bloqueado!
    with pytest.raises(PermissionError):
        enxoval.escalar_para_n3(
            delegacao_id=did,
            solicitante_nivel="N1",
            solicitante_executor="atlas",
            motivo_escalonamento="Quero pular direto ao N3",
            tentativas_n2="Nenhuma",
        )
    assert len(tartaro.listar_erros(categoria="escalonamento_bloqueado")) >= 1

    # N2 sem ser executor agy -> bloqueado!
    with pytest.raises(PermissionError):
        enxoval.escalar_para_n3(
            delegacao_id=did,
            solicitante_nivel="N2",
            solicitante_executor="ollama_fila",
            motivo_escalonamento="Executor errado",
            tentativas_n2="Nenhuma",
        )

    # N2 com executor agy e delegação ativa -> autorizado!
    esc = enxoval.escalar_para_n3(
        delegacao_id=did,
        solicitante_nivel="N2",
        solicitante_executor="agy",
        motivo_escalonamento="Refatoração multi-módulo além do escopo N2",
        tentativas_n2="Rodado pytest e isolado deadlock em 2 tentativas no agy",
    )
    assert esc["ok"] is True
    assert esc["solicitante_nivel"] == "N2"
    assert esc["solicitante_executor"] == "agy"
    assert esc["destino_executor"] == "claude-code"


def test_rotas_http_tartaro_enxoval_n3(monkeypatch):
    monkeypatch.setattr("gateway.procs.launchd_jobs", lambda: [])
    monkeypatch.setattr("gateway.demeter.coletar_saude", lambda: {"postgres_ativo": False, "bancos": [], "backup": {}})
    monkeypatch.setattr("gateway.egide.coletar_saude", lambda: {"postura_pct": 100.0, "portas_publicas": 0, "criticas": 0})
    monkeypatch.setattr("gateway.hestia.coletar_saude", lambda: {"livre_gb": 50.0, "uso_pct": 50.0})

    with TestClient(main.app) as c:
        r_tar = c.get("/v1/tartaro")
        assert r_tar.status_code == 200
        assert r_tar.json()["nome"] == "🌋 Tártaro"

        r_met = c.get("/v1/tartaro/metricas?forcar=true")
        assert r_met.status_code == 200
        assert r_met.json()["total_metricas"] == 700

        r_ctx = c.get("/v1/tartaro/contexto-llms/atlas")
        assert r_ctx.status_code == 200
        assert "TÁRTARO" in r_ctx.json()["bloco_contexto"]

        r_enx = c.get("/v1/enxoval")
        assert r_enx.status_code == 200
        assert r_enx.json()["total_agentes"] == 21

        d = atlas.criar_delegacao(alvo="cerbero:http_n3", titulo="Erro HTTP N3", acao_pedida="Tratar em N2", origem="cerbero")
        # Tentativa N1 -> HTTP 403
        r_blq = c.post("/v1/admin/n3/escalonar", headers=ADMIN_HDR, json={
            "delegacao_id": d["delegacao_id"],
            "solicitante_nivel": "N1",
            "solicitante_executor": "cerbero",
            "motivo_escalonamento": "Tentativa direta",
            "tentativas_n2": "Nenhuma",
        })
        assert r_blq.status_code == 403

        # N2 (agy) -> HTTP 200
        r_ok = c.post("/v1/admin/n3/escalonar", headers=ADMIN_HDR, json={
            "delegacao_id": d["delegacao_id"],
            "solicitante_nivel": "N2",
            "solicitante_executor": "agy",
            "motivo_escalonamento": "Necessita revisão arquitetural profunda no N3",
            "tentativas_n2": "Tentativa 1 e 2 via agy documentadas",
        })
        assert r_ok.status_code == 200
        eid = r_ok.json()["escalonamento_id"]

        r_list = c.get("/v1/n3/escalonamentos")
        assert r_list.status_code == 200
        assert any(x["escalonamento_id"] == eid for x in r_list.json()["escalonamentos"])


def test_tartaro_sincronizacao_idempotente_filtros_e_acoes(monkeypatch):
    """Sincronização histórica é idempotente; filtros, resolver erro, reabilitar modelo e redirect /tartaro funcionam."""
    monkeypatch.setattr("gateway.procs.launchd_jobs", lambda: [])
    monkeypatch.setattr("gateway.demeter.coletar_saude", lambda: {"postgres_ativo": False, "bancos": [], "backup": {}})
    monkeypatch.setattr("gateway.egide.coletar_saude", lambda: {"postura_pct": 100.0, "portas_publicas": 0, "criticas": 0})
    monkeypatch.setattr("gateway.hestia.coletar_saude", lambda: {"livre_gb": 50.0, "uso_pct": 50.0})

    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('falador', '{}', 'active', 0, 0)")
    db.garantir_modelo("gemma4:e4b")
    now = time.time()
    for i in range(3):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, duration_s, error) "
            "VALUES(?, 'falador', 'videos', 'roteiro', 'gemma4:e4b', 'chat', 1, 'failed', ?, 45.0, 'timed out waiting for llama-server')",
            (f"sync_idem_{i}", now - i * 10),
        )

    s1 = tartaro.sincronizar_historico()
    assert s1["ok"] is True
    tot_1 = tartaro.resumo_tartaro()["total_ocorrencias"]
    s2 = tartaro.sincronizar_historico()
    assert s2["ok"] is True
    tot_2 = tartaro.resumo_tartaro()["total_ocorrencias"]
    assert tot_2 == tot_1 and tot_1 >= 3

    tartaro.banir_modelo("gemma4:e4b", motivo="instável em teste", categoria_principal="timeout", agente_afetado="orfeu")

    # Filtros severidade, origem e q no módulo e na rota HTTP
    filtrados = tartaro.listar_erros(severidade="alta", origem="ai_queue", q="llama-server")
    assert len(filtrados) >= 1
    eid = filtrados[0]["erro_id"]

    with TestClient(main.app) as c:
        r_red = c.get("/tartaro", follow_redirects=False)
        assert r_red.status_code == 307
        assert r_red.headers.get("location") == "/#tartaro"

        r_filt = c.get("/v1/tartaro/erros?severidade=alta&origem=ai_queue&q=llama-server")
        assert r_filt.status_code == 200
        assert any(x["erro_id"] == eid for x in r_filt.json()["erros"])

        # Resolver erro (401 sem admin, 200 com admin)
        assert c.post(f"/v1/admin/tartaro/erros/{eid}/resolver", json={"resolucao": "ok"}).status_code == 401
        r_res = c.post(f"/v1/admin/tartaro/erros/{eid}/resolver", headers=ADMIN_HDR, json={"resolucao": "Ajustado num_ctx"})
        assert r_res.status_code == 200
        assert r_res.json()["status"] == "resolvido"
        assert tartaro.obter_erro(eid)["status"] == "resolvido"

        # Reabilitar modelo (401 sem admin, 200 com admin)
        assert c.post("/v1/admin/tartaro/modelos/gemma4:e4b/reabilitar").status_code == 401
        r_reab = c.post("/v1/admin/tartaro/modelos/gemma4:e4b/reabilitar", headers=ADMIN_HDR)
        assert r_reab.status_code == 200
        assert r_reab.json()["status"] == "reabilitado"
        assert len(tartaro.modelos_no_tartaro(apenas_banidos=True)) == 0


def test_panel_html_aba_dedicada_tartaro():
    """panel.html expõe a aba dedicada 🌋 Tártaro com rotas e preserva invariantes de TABS e start()."""
    html = Path(main.PANEL).read_text(encoding="utf-8")
    assert '["tartaro","🌋 Tártaro"]' in html
    assert '"tartaro"' in html.split("const GUARD_TABS=new Set([", 1)[1].split("]);", 1)[0]
    assert "async tartaro(v){" in html
    for trecho in (
        "/v1/tartaro/erros",
        "/v1/tartaro/contexto-llms",
        "/v1/admin/tartaro/erros/",
        "/v1/admin/tartaro/modelos/",
        "tarVerErro",
    ):
        assert trecho in html
    assert html.count("\nstart();\n") == 1
    assert html.rstrip().endswith("</html>")
