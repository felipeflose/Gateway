"""Testes do Panteão completo: Héstia (Hefesto), Égide (Zeus), Hermes (Apolo), Prometeu (Métis), APIs e HTML."""
from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from gateway import atlas, db, egide, hermes, hestia, main, panteao, prometeu, sdlc_metricas


def test_catalogo_panteao_tem_7_pares_com_contexto_historico():
    assert len(panteao.PANTEAO) == 13
    pares = {k: v["n2_nome"] for k, v in panteao.PANTEAO.items()}
    assert pares == {
        "cerbero": "Hades",
        "odisseu": "Atena",
        "atlas": "Têmis",
        "hestia": "Hefesto",
        "egide": "Zeus",
        "hermes": "Apolo",
        "prometeu": "Métis",
        "argos": "Ártemis",
        "mnemosine": "Clio",
        "nemesis": "Dike",
        "arquimedes": "Euclides",
        "demeter": "Perséfone",
        "socrates": "Platão",
    }
    for info in panteao.PANTEAO.values():
        assert len(info["historia"]) > 40
        assert len(info["relacao_n2"]) > 20
        assert len(info["visual_animacao"]) > 20


def test_hestia_autocura_ssd_e_delega_para_hefesto_quando_critico():
    # 1. SSD em 17 GB -> limpeza libera 4 GB -> 21 GB -> autocura
    r1 = hestia.rodar_ciclo(
        saude_override={"ssd_livre_gb": 17.0, "ssd_total_gb": 250.0, "ssd_uso_pct": 93.0, "pg_total_mb": 200.0, "bancos": [], "ultimo_backup": None},
        limpar_fn=lambda: 4.0,
    )
    assert r1["ok"] is True and r1["acoes"][0]["status"] == "autocura"

    # 2. SSD em 10 GB -> limpeza libera só 1 GB -> 11 GB (< 15) -> delega para Hefesto
    r2 = hestia.rodar_ciclo(
        saude_override={"ssd_livre_gb": 10.0, "ssd_total_gb": 250.0, "ssd_uso_pct": 96.0, "pg_total_mb": 200.0, "bancos": [], "ultimo_backup": None},
        limpar_fn=lambda: 1.0,
    )
    assert r2["acoes"][0]["status"] == "delegado"
    dels = atlas.listar_delegacoes(origem="hestia")
    assert len(dels) == 1 and dels[0]["origem"] == "hestia"


def test_egide_detecta_porta_publica_e_gera_sbom_e_delega_para_zeus(tmp_path, monkeypatch):
    from gateway import sdlc_seguranca
    monkeypatch.setattr(sdlc_seguranca.ScannerSeguranca, "_scan_sca", lambda self: None)
    repo = tmp_path / "appsec"
    repo.mkdir()
    (repo / "requirements.txt").write_text("pytest==9.0.0\n")
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES('appsec', ?, 'active', 0, 0)",
        (json.dumps({"description": "sec", "owner": "felipe", "sdlc": {"pasta": str(repo)}}),),
    )

    r = egide.rodar_ciclo(
        escanear_repos=True,
        portas_override=[{"port": 9999, "pid": 1234, "command": "python -m http.server"}],
    )
    assert r["ok"] is True
    assert r["saude"]["portas_publicas"] == 1
    assert r["saude"]["sboms_gerados"] >= 1
    assert any(a["tipo"] == "sbom_gerado" and a["status"] == "autocura" for a in r["acoes"])
    assert any(a["tipo"] == "porta_publica" and a["status"] == "delegado" for a in r["acoes"])
    assert len(atlas.listar_delegacoes(origem="egide")) == 1


def test_hermes_destrava_outbox_e_delega_mortos_para_apolo():
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('falador', '{}', 'active', 0, 0)")
    now = time.time()
    # Mensagem presa há 10 min -> autocura
    db.execute(
        "INSERT INTO wa_outbox(envio_id, app, kind, body, status, attempts, next_at, created_at, updated_at) "
        "VALUES('env_preso', 'falador', 'text', '{}', 'pendente', 1, ?, ?, ?)",
        (now - 600, now - 700, now - 600),
    )
    # Mensagem morta -> delega para Apolo
    db.execute(
        "INSERT INTO wa_outbox(envio_id, app, kind, body, status, attempts, next_at, last_error, created_at, updated_at) "
        "VALUES('env_morto', 'falador', 'text', '{}', 'morto', 5, ?, 'socket fechado', ?, ?)",
        (now - 100, now - 900, now - 100),
    )

    r = hermes.rodar_ciclo(agora=now)
    assert r["ok"] is True
    tipos = {a["tipo"]: a["status"] for a in r["acoes"]}
    assert tipos["outbox_reativado"] == "autocura"
    assert tipos["wa_morto"] == "delegado"
    assert db.one("SELECT next_at FROM wa_outbox WHERE envio_id='env_preso'")["next_at"] >= now
    assert len(atlas.listar_delegacoes(origem="hermes")) == 1


def test_prometeu_identifica_modelo_fraco_e_delega_para_metis():
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    db.garantir_modelo("modelo-ruim:3b")
    now = time.time()
    for i in range(6):
        st = "completed" if i == 0 else "failed"  # 1/6 = 16.7% (< 50%)
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, duration_s) "
            "VALUES(?, 'admin', 'sdlc', 'x', 'modelo-ruim:3b', 'generate', 5, ?, ?, 12.0)",
            (f"tp_{i}", st, now - 60),
        )

    r = prometeu.rodar_ciclo(agora=now)
    assert r["ok"] is True
    assert r["saude"]["modelos_fracos"] == 1
    tipos = {a["tipo"]: a["status"] for a in r["acoes"]}
    assert tipos["calibracao_perfil"] == "autocura"
    assert tipos["modelo_fraco"] == "delegado"
    assert len(atlas.listar_delegacoes(origem="prometeu")) == 1


def test_rotas_panteao_prometheus_e_panel_html():
    cl = TestClient(main.app)
    r = cl.get("/v1/panteao")
    assert r.status_code == 200
    body = r.json()
    assert len(body["agentes"]) == 13
    assert body["resumo_global"]["total_agentes"] == 13
    assert body["resumo_global"]["score_arquitetura_pct"] is not None

    assert cl.get("/v1/admin/panteao").status_code == 401
    hdr = {"Authorization": "Bearer admin-test"}
    assert cl.get("/v1/admin/panteao/hestia", headers=hdr).status_code == 200
    assert cl.post("/v1/admin/panteao/hestia/pausar", headers=hdr).json()["pausado"] is True
    assert cl.post("/v1/admin/panteao/hestia/retomar", headers=hdr).json()["pausado"] is False

    prom = sdlc_metricas.exportar_prometheus()
    assert "hestia_total_incidentes" in prom and "prometeu_total_incidentes" in prom

    html = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()
    for txt in ('["panteao","⚡ Panteão"]', "async panteao(v){", "/v1/admin/panteao", "Fila Unificada de Delegações do Panteão"):
        assert txt in html


def test_prometeu_rebaixa_14b_com_timeouts_e_promove_7b_para_atlas(monkeypatch):
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    db.garantir_modelo("qwen2.5-coder:14b")
    db.garantir_modelo("qwen2.5-coder:7b")
    now = time.time()
    # 14b com 4 timeouts em 24h -> deve entrar em quarentena
    for i in range(4):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, duration_s, error) "
            "VALUES(?, 'admin', 'atlas', 'diag', 'qwen2.5-coder:14b', 'generate', 0, 'failed', ?, 360.1, 'timed out')",
            (f"t14_{i}", now - 300 - i * 60),
        )
    # 7b rápido e 100% ok -> deve virar o titular!
    for i in range(5):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, duration_s) "
            "VALUES(?, 'admin', 'sdlc', 'prog', 'qwen2.5-coder:7b', 'generate', 5, 'completed', ?, 28.0)",
            (f"t7_{i}", now - 200 - i * 30),
        )

    r = prometeu.rodar_ciclo(agora=now, instalados_override=["qwen2.5-coder:14b", "qwen2.5-coder:7b", "qwen2.5vl:7b"])
    assert r["ok"] is True
    assert r["calibracao"]["novo"] == "qwen2.5-coder:7b"
    assert r["saude"]["modelos_quarentena"] == 1
    assert any(a["tipo"] == "troca_modelo_padrao" and a["status"] == "autocura" for a in r["acoes"])
    assert any(a["tipo"] == "quarentena_timeout" and a["alvo"] == "qwen2.5-coder:14b" for a in r["acoes"])

    # atlas.modelo_preferido() passa a obedecer automaticamente ao Prometeu!
    monkeypatch.delenv("ATLAS_MODEL", raising=False)
    monkeypatch.setattr(atlas, "_modelos_instalados_fila", lambda: ["qwen2.5-coder:14b", "qwen2.5-coder:7b"])
    assert atlas.modelo_preferido() == "qwen2.5-coder:7b"


def test_todos_os_7_guardioes_tem_slos_e_prometheus():
    est = panteao.estado_completo_panteao()
    assert len(est["agentes"]) == 13
    assert est["resumo_global"]["nota_slos_global_pct"] is not None
    for a in est["agentes"]:
        assert len(a["slos"]) >= 4, f"{a['id']} precisa de >= 4 SLOs"
        assert a["nota_slos_pct"] is not None
    cerb = next(a for a in est["agentes"] if a["id"] == "cerbero")
    assert len(cerb["slos"]) == 6

    prom = sdlc_metricas.exportar_prometheus()
    assert "cerbero_nota_slos_pct " in prom
    assert "cerbero_taxa_timeout_24h_pct " in prom
    assert "cerbero_espera_p95_s " in prom
    assert "atlas_nota_slos_pct " in prom
    assert "prometeu_nota_slos_pct " in prom
    assert "arquimedes_nota_slos_pct " in prom
    assert "demeter_nota_slos_pct " in prom
    assert "socrates_nota_slos_pct " in prom
    assert "arquitetura_score_pct " in prom
    assert "bancos_saude_pct " in prom


def test_prometeu_escolhe_visao_respeita_quarentena_ctx_e_manifesto(monkeypatch):
    from gateway import macmem
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('investigador', '{}', 'active', 0, 0)")
    for m in ("qwen2.5-coder:1.5b", "qwen2.5vl:7b", "qwen2.5vl:3b", "phi4:14b", "gemma2:9b", "qwen2.5:3b"):
        db.garantir_modelo(m)

    monkeypatch.setattr(macmem, "estado", lambda **k: {"nivel": 1, "livre_gb": 7.5, "total_gb": 16.0, "swap_gb": 0.5})
    permitidos_inv = ["phi4:14b", "gemma2:9b", "qwen2.5:3b", "qwen2.5vl:7b", "qwen2.5vl:3b"]

    # 1. Visão com imagens nunca devolve modelo de código; limita 7B a num_ctx 4096
    e1 = prometeu.escolher_arma_para_tarefa(
        tem_imagens=True,
        instalados=["qwen2.5-coder:1.5b", "qwen2.5vl:7b", "qwen2.5vl:3b"],
        modelos_permitidos=permitidos_inv,
    )
    assert e1["funcao"] == "visao"
    assert e1["model"] == "qwen2.5vl:7b"
    assert e1["num_ctx"] == 4096

    # 2. Se qwen2.5vl:7b entra em quarentena por timeouts, desvia para qwen2.5vl:3b (num_ctx 8192)
    now = time.time()
    for i in range(3):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, duration_s, error) "
            "VALUES(?, 'investigador', 'investigador', 'ver frames', 'qwen2.5vl:7b', 'generate', 4, 'failed', ?, 900.0, 'timed out')",
            (f"tv7_{i}", now - 120 - i * 60),
        )
    e2 = prometeu.escolher_arma_para_tarefa(
        funcao="visao",
        tem_imagens=True,
        instalados=["qwen2.5-coder:1.5b", "qwen2.5vl:7b", "qwen2.5vl:3b"],
        modelos_permitidos=permitidos_inv,
    )
    assert e2["model"] == "qwen2.5vl:3b"
    assert e2["num_ctx"] == 8192

    # 3. Para análise com phi4:14b em quarentena, escolhe modelo permitido saudável (nunca fora do manifesto)
    for i in range(3):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, duration_s, error) "
            "VALUES(?, 'investigador', 'investigador', 'sintese', 'phi4:14b', 'generate', 4, 'failed', ?, 900.0, 'timed out')",
            (f"tp14_{i}", now - 120 - i * 60),
        )
    e3 = prometeu.escolher_arma_para_tarefa(
        funcao="analise",
        instalados=["qwen2.5-coder:1.5b", "phi4:14b", "gemma2:9b", "qwen2.5:3b"],
        modelos_permitidos=permitidos_inv,
    )
    assert e3["model"] in ("gemma2:9b", "qwen2.5:3b")
    assert e3["model"] in permitidos_inv
