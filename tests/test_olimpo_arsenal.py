"""Testes do Arsenal de Armas (LLMs), 3 novos guardiões (Argos, Mnemosine, Nêmesis), 👑 Olimpo Master e Menu 1-para-1."""
from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from gateway import argos, arquimedes, arsenal, atlas, db, demeter, main, mnemosine, nemesis, olimpo


def test_arsenal_classifica_armas_por_parametros_e_funcao():
    assert arsenal.descrever_arma("qwen2.5:0.5b")["classe"] == "adaga_relampago"
    assert arsenal.descrever_arma("smollm2:135m")["classe"] == "adaga_relampago"
    assert arsenal.descrever_arma("qwen2.5-coder:3b")["classe"] == "arco_bronze"
    assert arsenal.descrever_arma("qwen2.5-coder:7b")["classe"] == "espada_celeste"
    assert arsenal.descrever_arma("qwen2.5vl:7b")["classe"] == "lanca_espelho"
    assert arsenal.descrever_arma("qwen2.5-coder:14b")["classe"] == "martelo_tita"
    assert arsenal.descrever_arma("qwen2.5-coder:32b")["classe"] == "catapulta_tartaro"
    assert arsenal.descrever_arma("nomic-embed-text:latest")["classe"] == "bussola_runica"
    assert arsenal.descrever_arma("whisper-large-v3-turbo")["classe"] == "trombeta_eco"
    assert arsenal.descrever_arma("n2")["classe"] == "raio_olimpo_n2"

    inv = arsenal.inventario_arsenal(
        instalados=["qwen2.5-coder:7b", "qwen2.5-coder:14b"],
        titular="qwen2.5-coder:7b",
        quarentena=["qwen2.5-coder:14b"],
    )
    assert inv["titular"]["modelo"] == "qwen2.5-coder:7b"
    assert inv["armas_instaladas"][0]["eh_titular"] is True
    assert inv["armas_instaladas"][1]["em_quarentena"] is True


def test_argos_autocura_e_delegacao_artemis():
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('falador', '{}', 'active', 0, 0)")
    apps_fake = [{"name": "falador", "status": "active", "running": False, "processes": [{"running": False}]}]

    # Com restart habilitado e sucesso -> autocura (não delega)
    r1 = argos.rodar_ciclo(apps_override=apps_fake, religar_fn=lambda n: (True, "ok"), permitir_restart=True)
    assert r1["ok"] is True and r1["acoes"][0]["status"] == "autocura"
    assert atlas.listar_delegacoes(origem="argos") == []

    # Quando falha ao religar -> delega para 🏹 Ártemis
    r2 = argos.rodar_ciclo(apps_override=apps_fake, religar_fn=lambda n: (False, "erro"), permitir_restart=True)
    assert r2["acoes"][0]["status"] == "delegado"
    assert len(atlas.listar_delegacoes(origem="argos")) == 1


def test_mnemosine_resync_autocura_e_delegacao_clio():
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, catalog_synced, catalog_error, created_at, updated_at) "
        "VALUES('falador', '{}', 'active', 0, 'pendente', 0, 0)"
    )
    r1 = mnemosine.rodar_ciclo(om_override=(True, "1.5.0"), sync_fn=lambda a: (True, ""))
    assert r1["ok"] is True and any(a["tipo"] == "resync_catalogo" and a["status"] == "autocura" for a in r1["acoes"])
    assert atlas.listar_delegacoes(origem="mnemosine") == []

    # OpenMetadata offline -> delega para 📚 Clio
    r2 = mnemosine.rodar_ciclo(om_override=(False, "connection refused"))
    assert any(a["tipo"] == "openmetadata_offline" and a["status"] == "delegado" for a in r2["acoes"])
    assert len(atlas.listar_delegacoes(origem="mnemosine")) == 1


def test_nemesis_expurgo_autocura_e_delegacao_dike():
    now = time.time()
    # 1 evento expirado (>30d) + 30 negados em 24h
    db.execute("INSERT INTO audit_events(ts, module, action, status) VALUES(?, 'core', 'old', 'ok')", (now - (nemesis.RETENCAO_DIAS + 10) * 86400,))
    for _ in range(28):
        db.execute("INSERT INTO audit_events(ts, module, action, status) VALUES(?, 'core', 'auth', 'denied')", (now - 60,))

    expurgou = []
    r = nemesis.rodar_ciclo(agora=now, purge_fn=lambda: expurgou.append(1))
    assert r["ok"] is True and len(expurgou) == 1
    tipos = {a["tipo"]: a["status"] for a in r["acoes"]}
    assert tipos["expurgo_auditoria"] == "autocura"
    assert tipos["pico_negados"] == "delegado"
    assert len(atlas.listar_delegacoes(origem="nemesis")) == 1


def test_olimpo_master_roteamento_api_e_menu_pareado():
    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}

    # Públicos para OpenBot / dashboards
    r_st = cl.get("/v1/olimpo/status")
    assert r_st.status_code == 200
    assert "Panorama ao vivo do Olimpo" in r_st.json()["resumo_texto"]
    assert len(r_st.json()["agentes"]) == 14

    r_ar = cl.get("/v1/arsenal")
    assert r_ar.status_code == 200 and len(r_ar.json()["classes"]) >= 8

    # Admin exigido para comandos
    assert cl.post("/v1/admin/olimpo/comando", json={"mensagem": "status"}).status_code == 401

    # Comando de status geral
    r_rel = cl.post("/v1/admin/olimpo/comando", headers=hdr, json={"mensagem": "o que está acontecendo agora?", "canal": "openbot"})
    assert r_rel.status_code == 200 and r_rel.json()["acao"] == "relatorio"

    # Comando direcionado a um guardião (Nêmesis)
    r_nem = cl.post("/v1/admin/olimpo/comando", headers=hdr, json={"mensagem": "checar auditoria", "canal": "openbot"})
    assert r_nem.status_code == 200 and r_nem.json()["acao"] == "rodar_guardiao" and r_nem.json()["destino"] == "nemesis"

    # Menu 1-para-1 no panel.html: cada item tem seu guardião imediatamente ao lado
    html = Path(main.PANEL).read_text(encoding="utf-8")
    pares_menu = [
        '["overview","Visão geral"],["olimpo","👑 Olimpo"],["socrates","🗣️ Sócrates"]',
        '["arquitetura","🏛️ Arquitetura"],["arquimedes","📐 Arquimedes"]',
        '["apps","Apps"],["argos","👁️ Argos"]',
        '["procs","Processos"],["egide","🛡️ Égide"]',
        '["ai","Fila de IA"],["cerbero","🐺 Cérbero"]',
        '["esteira","Esteira SDLC"],["atlas","🏛️ Atlas"]',
        '["modelos","Modelos"],["prometeu","🔥 Prometeu"]',
        '["disco","Disco"],["hestia","🏺 Héstia"]',
        '["bancos","🗄️ Bancos"],["demeter","🌿 Deméter"]',
        '["whatsapp","WhatsApp"],["hermes","⚡ Hermes"]',
        '["catalog","Catálogo"],["mnemosine","📜 Mnemosine"]',
        '["jira","Jira"],["odisseu","🧭 Odisseu"]',
        '["audit","Auditoria"],["nemesis","⚖️ Nêmesis"]',
    ]
    for par in pares_menu:
        assert par in html, f"Par ausente no menu: {par}"
    assert "Arsenal do Olimpo" in html
    assert "async olimpo(v){" in html
    assert "async arquitetura(v){" in html
    assert "async arquimedes(v){" in html
    assert "async bancos(v){" in html
    assert "async demeter(v){" in html
    assert "/v1/admin/panteao/chamar-n2" in html
    assert "/v1/admin/bancos/resumo" in html
    assert "<svg viewBox=" in html


def test_arquimedes_valida_8_pilares_delega_euclides_e_rotas_n2(tmp_path, monkeypatch):
    mapa = arquimedes.mapa_arquitetura()
    assert mapa["total_pilares"] == 8
    assert 0.0 <= mapa["score_arquitetura_pct"] <= 100.0
    assert len(mapa["conexoes"]) >= 7
    for p in mapa["pilares"]:
        assert p["o_que_e"] and p["por_que_existe"] and p["como_conecta"]
        assert len(p["checks"]) >= 4
        assert 0.0 <= p["score_pct"] <= 100.0

    # Pilar crítico (< 50%) deve gerar delegação para 🏛️ Euclides
    mapa_crit = {
        "score_arquitetura_pct": 40.0,
        "saudaveis": 0,
        "atencao": 0,
        "criticos": 1,
        "total_pilares": 1,
        "n2_offline": {"plist_instalado": True, "launchd_carregado": True, "script_pronto": True, "agy_disponivel": True},
        "pilares": [{
            "id": "dados_catalogo",
            "nome": "Fundações de Dados",
            "score_pct": 25.0,
            "status": "critico",
            "checks": [{"nome": "PG ativo", "ok": False, "detalhe": "offline"}],
        }],
    }
    rc = arquimedes.rodar_ciclo(mapa_override=mapa_crit)
    assert rc["ok"] is True
    assert any(a["tipo"] == "pilar_critico" and a["status"] == "delegado" for a in rc["acoes"])
    assert len(atlas.listar_delegacoes(origem="arquimedes")) == 1

    # Rotas HTTP: /v1/arquitetura, /v1/panteao/n2-status, POST /v1/admin/panteao/chamar-n2
    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}
    assert cl.get("/v1/arquitetura").status_code == 200
    assert cl.get("/v1/arquitetura").json()["total_pilares"] == 8
    r_n2s = cl.get("/v1/panteao/n2-status")
    assert r_n2s.status_code == 200 and "launchd_carregado" in r_n2s.json()

    assert cl.post("/v1/admin/panteao/chamar-n2").status_code == 401
    chamou = []
    with monkeypatch.context() as mp:
        mp.setattr(arquimedes, "N2_LOCK", tmp_path / "n2.lock")
        mp.setattr(arquimedes.subprocess, "Popen", lambda *a, **kw: chamou.append((a, kw)))
        r_run = cl.post("/v1/admin/panteao/chamar-n2?forcar=true", headers=hdr)
    assert r_run.status_code == 200 and r_run.json()["ok"] is True
    assert len(chamou) == 1

    # Olimpo roteia pedido de arquitetura para 📐 Arquimedes
    r_ol = cl.post("/v1/admin/olimpo/comando", headers=hdr, json={"mensagem": "validar arquitetura", "canal": "openbot"})
    assert r_ol.status_code == 200 and r_ol.json()["acao"] == "rodar_guardiao" and r_ol.json()["destino"] == "arquimedes"


def test_demeter_bancos_autocura_delegacao_persefone_e_rotas(tmp_path, monkeypatch):
    # Simula bancos: 1 saudável e 1 com tabela sem PK, órfãos sem FK e backup falho
    saude = demeter.coletar_saude(
        dba_override={
            "em": time.time() - 100,
            "bancos": {
                "gateway_db": {"banco": "gateway_db", "tabelas": 20, "ligacoes": 14, "sem_chave_primaria": [], "sem_ligacao": []},
                "falador_db": {
                    "banco": "falador_db", "tabelas": 50, "ligacoes": 30,
                    "sem_chave_primaria": ["copia_tmp"],
                    "sem_ligacao": [{"tabela": "llm_requests", "coluna": "task_id", "pai": "tasks.task_id", "orfaos": 12}],
                },
            },
        },
        backup_override={
            "ok": False, "em": time.time() - 60,
            "bancos": {
                "gateway_db": {"conferido": True, "bytes": 10_000_000},
                "falador_db": {"conferido": False, "bytes": 0, "erro": "dump vazio"},
            },
        },
        pg_override={
            "gateway_db": {"mb": 200.0, "conexoes": 3, "cache_hit_pct": 99.5},
            "falador_db": {"mb": 500.0, "conexoes": 2, "cache_hit_pct": 98.1},
        },
    )
    assert saude["total_bancos"] == 2
    assert saude["tabelas_sem_pk"] == 1
    assert saude["orfaos_total"] == 12
    assert saude["backup"]["conferido_pct"] == 50.0

    # Rodar ciclo de Deméter -> gera autocura de diagrama + delegações para 🌾 Perséfone
    diags = []
    rc = demeter.rodar_ciclo(saude_override=saude, diagrama_fn=lambda b: diags.append(b) or {"banco": b})
    assert rc["ok"] is True
    tipos = {a["tipo"] for a in rc["acoes"]}
    assert "tabela_sem_pk" in tipos and "orfaos_sem_fk" in tipos and "backup_banco_falho" in tipos
    dels = atlas.listar_delegacoes(origem="demeter")
    assert len(dels) == 3

    # Rotas HTTP: /v1/bancos/resumo, diagrama SVG e proteção contra path traversal
    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}
    assert cl.get("/v1/bancos/resumo").status_code == 200
    assert cl.get("/v1/admin/bancos/resumo").status_code == 401
    assert cl.get("/v1/admin/bancos/resumo", headers=hdr).status_code == 200
    assert cl.get("/v1/admin/bancos/..etc/diagrama.svg", headers=hdr).status_code == 400

    # Olimpo roteia pedido de bancos para 🌿 Deméter
    r_dm = cl.post("/v1/admin/olimpo/comando", headers=hdr, json={"mensagem": "auditar bancos de dados postgres", "canal": "openbot"})
    assert r_dm.status_code == 200 and r_dm.json()["acao"] == "rodar_guardiao" and r_dm.json()["destino"] == "demeter"


def test_log_central_middleware_http_filtros_e_post_audit_log():
    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}

    # 1. Middleware HTTP grava 404 e 401 automaticamente em audit_events (module='http')
    assert cl.get("/rota-inexistente-teste").status_code == 404
    assert cl.get("/v1/admin/panteao").status_code == 401

    # 2. Endpoint POST /v1/audit/log aceita log externo e salva no log central
    r_log = cl.post(
        "/v1/audit/log",
        headers=hdr,
        json={"module": "falador", "action": "render_falhou", "status": "failed", "target": "short_123", "error": "timeout remotion", "latency_ms": 420},
    )
    assert r_log.status_code == 200 and r_log.json()["ok"] is True

    # 3. Ruído de catalog.om_write pode ser filtrado quando desejado
    from gateway import audit
    audit.record("catalog", "om_write", status="ok", target="table_x")

    r_all = cl.get("/v1/audit?limit=100", headers=hdr)
    assert r_all.status_code == 200
    body = r_all.json()
    assert body["resumo_24h"] is not None
    mods = {e["module"] for e in body["events"]}
    assert "http" in mods and "falador" in mods and "catalog" in mods

    # 4. Filtro status=erro agrupa erro, error e failed; q= busca por texto; ocultar_ruido esconde catalog.om_write
    r_err = cl.get("/v1/audit?status=erro&q=remotion", headers=hdr)
    assert r_err.status_code == 200 and len(r_err.json()["events"]) >= 1
    assert r_err.json()["events"][0]["action"] == "render_falhou"

    r_clean = cl.get("/v1/audit?ocultar_ruido=true&limit=100", headers=hdr)
    assert not any(e["module"] == "catalog" and e["action"] == "om_write" for e in r_clean.json()["events"])

    # 5. Nêmesis contabiliza 'failed' e retorna por_modulo + ultimos_erros
    sn = nemesis.coletar_saude()
    assert sn["erros_24h"] >= 2
    assert sn["negados_24h"] >= 1
    assert sn["middleware_http_ativo"] is True
    assert len(sn["por_modulo"]) >= 2
    assert len(sn["ultimos_erros"]) >= 1


def test_prometeu_armas_por_agente_e_manuais_md(tmp_path, monkeypatch):
    from gateway import playbooks, prometeu

    monkeypatch.setattr(playbooks, "PLAYBOOKS_DIR", tmp_path / "playbooks")
    criados = playbooks.garantir_playbooks()
    assert len(criados) == 16
    assert (tmp_path / "playbooks" / "cerbero.md").is_file()

    # 1. Escolha de arma por perfil: cerbero prefere modelo leve/rápido (3b) e atlas prefere código (14b) quando 7b não está instalado
    f_cerb = prometeu.arma_para_agente("cerbero", instalados=["qwen2.5-coder:3b", "qwen2.5-coder:14b"])
    f_atlas = prometeu.arma_para_agente("atlas", instalados=["qwen2.5-coder:3b", "qwen2.5-coder:14b"])
    assert f_cerb["modelo"] == "qwen2.5-coder:3b" and f_cerb["num_ctx"] == 4096
    assert f_atlas["modelo"] == "qwen2.5-coder:14b" and f_atlas["num_ctx"] == 8192

    # 2. preparar_combate injeta o Manual .md sem duplicar e respeita num_ctx do perfil
    mod, p_enr, opts, meta = prometeu.preparar_combate("cerbero", "Analise a fila", modelo_override="qwen2.5-coder:3b")
    assert mod == "qwen2.5-coder:3b" and opts["num_ctx"] == 4096
    assert "[MANUAL OPERACIONAL DO AGENTE (cerbero.md" in p_enr and meta["playbook_injetado"] is True
    _, p_dup, _, meta2 = prometeu.preparar_combate("cerbero", p_enr, modelo_override="qwen2.5-coder:3b")
    assert p_dup == p_enr and meta2["playbook_injetado"] is False

    # 3. Se arma está saudável mas agente delega >= 40% para N2 -> Prometeu diagnostica 'melhorar_md' e reforça o .md!
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    for i in range(3):
        atlas.criar_delegacao(alvo=f"hermes:t{i}", titulo=f"Del {i}", acao_pedida="x", origem="hermes")
    mat = prometeu.matriz_armas_agentes(instalados_override=["qwen2.5-coder:7b"])
    hm_row = next(a for a in mat["agentes"] if a["agente"] == "hermes")
    assert hm_row["diagnostico_tipo"] == "melhorar_md"

    rc = prometeu.rodar_ciclo(instalados_override=["qwen2.5-coder:7b"])
    assert rc["ok"] is True
    assert any(a["tipo"] == "calibrar_playbook_md" and a["alvo"] == "hermes.md" for a in rc["acoes"])
    assert playbooks.ler_playbook("hermes")["licoes_count"] == 1

    # 4. Refinar .md via IA mockada e rotas HTTP
    r_ref = prometeu.refinar_playbook_com_ia(
        "hermes",
        pedir=lambda p, t: {
            "ok": True, "model": "qwen2.5-coder:7b", "task_id": "t_ref",
            "response": json.dumps({"resumo_melhoria": "Regras mais claras", "novo_markdown": "# Hermes Melhorado\n\n## Missão\nResolver outbox em N1 sempre que possível.\n\n## Anti-N2\nNunca delegar atraso simples."}),
        },
    )
    assert r_ref["ok"] is True and "Hermes Melhorado" in playbooks.ler_playbook("hermes")["conteudo"]

    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}
    assert cl.get("/v1/prometeu/matriz").status_code == 200
    assert cl.get("/v1/admin/prometeu/playbooks/cerbero", headers=hdr).status_code == 200
    assert cl.put("/v1/admin/prometeu/playbooks/cerbero", headers=hdr, json={"conteudo": "# Cerbero v2\n\n## Missão\nProteger os 16 GB com firmeza e precisão em N1."}).status_code == 200
    assert "Cerbero v2" in playbooks.ler_playbook("cerbero")["conteudo"]
    monkeypatch.setattr(prometeu, "_instalados_ollama", lambda: ["qwen2.5-coder:7b", "qwen2.5-coder:14b"])
    r_ov = cl.post("/v1/admin/prometeu/armas/cerbero", headers=hdr, json={"modelo": "qwen2.5-coder:7b"})
    assert r_ov.status_code == 200 and r_ov.json()["override_manual"] is True


def test_arena_prometeu_5_funcoes_campeoes_e_eleicao_automatica(tmp_path, monkeypatch):
    from gateway import arena_prometeu, playbooks, prometeu

    monkeypatch.setattr(playbooks, "PLAYBOOKS_DIR", tmp_path / "pb_arena")
    playbooks.garantir_playbooks()

    # `modelo-rapido:3b` acerta tudo em triagem_json; `modelo-sql:7b` acerta tudo em sql_dados e devsecops
    from tests.test_arena_honesta import _certa
    por_prompt = {t["prompt"]: (f, t["id"]) for f, ts in arena_prometeu.TAREFAS_FUNCAO.items() for t in ts}
    sabe = {"modelo-rapido:3b": {"triagem_json"}, "modelo-sql:7b": {"sql_dados", "devsecops"}}

    def fake_call(model: str, prompt: str, funcao: str):
        if funcao in sabe[model]:
            return json.dumps(_certa(*por_prompt[prompt])), 5.0, None
        return '{"errado": true}', 20.0, None

    r1 = arena_prometeu.avaliar_modelo("modelo-rapido:3b", funcoes=["triagem_json", "sql_dados"], chamar_fn=fake_call)
    r2 = arena_prometeu.avaliar_modelo("modelo-sql:7b", funcoes=["triagem_json", "sql_dados", "devsecops"], chamar_fn=fake_call)
    assert r1["boletim"]["triagem_json"]["nota_pct"] == 100.0
    assert r2["boletim"]["sql_dados"]["nota_pct"] == 100.0
    assert r2["boletim"]["devsecops"]["nota_pct"] == 100.0

    # Campeões por função são eleitos corretamente
    camps = arena_prometeu.campeoes_por_funcao(instalados=["modelo-rapido:3b", "modelo-sql:7b"])
    assert camps["triagem_json"]["campeao_geral"]["model"] == "modelo-rapido:3b"
    assert camps["sql_dados"]["campeao_geral"]["model"] == "modelo-sql:7b"
    assert camps["devsecops"]["campeao_geral"]["model"] == "modelo-sql:7b"

    # Prometeu elege automaticamente o campeão da Arena para cada agente conforme sua função!
    f_cerb = prometeu.arma_para_agente("cerbero", instalados=["modelo-rapido:3b", "modelo-sql:7b"])
    f_dem = prometeu.arma_para_agente("demeter", instalados=["modelo-rapido:3b", "modelo-sql:7b"])
    assert f_cerb["modelo"] == "modelo-rapido:3b" and "Campeão da Arena" in f_cerb["motivo"]
    assert f_dem["modelo"] == "modelo-sql:7b" and "Campeão da Arena" in f_dem["motivo"]

    # Garimpo mantém quem for campeão em alguma das 5 funções
    assert arena_prometeu.vale_manter_por_funcao("modelo-rapido:3b") is not None

    # Rotas HTTP da Arena
    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}
    r_ar = cl.get("/v1/prometeu/arena")
    assert r_ar.status_code == 200 and r_ar.json()["total_medidos_arena"] >= 2
    assert cl.post("/v1/admin/prometeu/arena/avaliar").status_code == 401
    assert cl.post("/v1/admin/prometeu/arena/instalar-campeao", headers=hdr, json={"model": "bad model; rm -rf"}).status_code == 400


def test_socrates_cadeia_olimpo_n1_n2_e_juiz_kpi(tmp_path, monkeypatch):
    from gateway import arena_prometeu, playbooks, prometeu, socrates

    monkeypatch.setattr(playbooks, "PLAYBOOKS_DIR", tmp_path / "pb_soc")
    playbooks.garantir_playbooks()

    # 1. Prometeu escolhe LLM pequena (1.5b) para Sócrates com num_ctx=2048
    f_soc = prometeu.arma_para_agente("socrates", instalados=["qwen2.5-coder:1.5b", "qwen2.5-coder:14b"])
    assert f_soc["modelo"] == "qwen2.5-coder:1.5b" and f_soc["num_ctx"] == 2048

    # 2. Prova juiz_kpi na Arena valida 100% quando a LLM pequena acerta BOM/ATENCAO/RUIM
    def fake_kpi(model, prompt, funcao):
        if "94.5%" in prompt or "1.2 GB" in prompt:
            return '{"veredito": "BOM", "pergunta": ""}', 1.1, None
        if "73.5%" in prompt or "95 s" in prompt:
            return '{"veredito": "ATENCAO", "pergunta": "Olimpo, o que falta para bater 80%?"}', 1.2, None
        return '{"veredito": "RUIM", "pergunta": "Olimpo, cobre ajuste imediato deste KPI crítico!"}', 1.3, None

    r_ar = arena_prometeu.avaliar_modelo("qwen2.5-coder:1.5b", funcoes=["juiz_kpi"], chamar_fn=fake_kpi)
    assert r_ar["boletim"]["juiz_kpi"]["nota_pct"] == 100.0

    # 3. Escada completa: N1 tenta autocura -> cria card na Esteira (NÃO delega ao N2 ainda!) -> só se Esteira falhar delega ao N2!
    repo_gw = tmp_path / "gw_fake"
    (repo_gw / "gateway").mkdir(parents=True)
    (repo_gw / "gateway" / "hermes.py").write_text("# hermes\n", encoding="utf-8")
    (repo_gw / "gateway" / "whatsapp.py").write_text("# wa\n", encoding="utf-8")
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES('gateway', ?, 'active', 0, 0)",
        (json.dumps({"jira_epic": "KAN-1", "sdlc": {"pasta": str(repo_gw), "testes": "pytest -q"}}),),
    )

    class JiraFake:
        def __init__(self):
            self.criados = []
        def criar(self, epico, tit, desc, labels):
            self.criados.append((epico, tit, labels))
            return f"KAN-{900 + len(self.criados)}"

    jf = JiraFake()
    kpis_fake = {
        "total_kpis": 2, "bons": 1, "atencao": 0, "ruins": 1, "nota_kpis_pct": 50.0,
        "kpis": [
            {"kpi_id": "hermes:wa_mortos", "kpi_nome": "⚡ Hermes · WA Mortos", "alvo_agente": "hermes", "app": None,
             "valor": "3", "meta": "= 0", "detalhe": "3 mortas", "ok": False, "severidade": "critica", "veredito_obj": "RUIM"},
            {"kpi_id": "cerbero:ok", "kpi_nome": "🐺 Cérbero · OK", "alvo_agente": "cerbero", "app": None,
             "valor": "100%", "meta": ">= 85%", "detalhe": "ok", "ok": True, "severidade": "ok", "veredito_obj": "BOM"},
        ],
    }
    from gateway import hermes
    monkeypatch.setattr(hermes, "rodar_ciclo", lambda: {"ok": True, "acoes": [], "slos": [{"id": "wa_mortos", "ok": False, "valor": 3, "unidade": ""}]})
    pedir_ru = lambda p, t: {"ok": True, "model": "qwen2.5-coder:1.5b", "response": '{"veredito": "RUIM", "pergunta": "Olimpo, por que Hermes tem 3 mensagens mortas?"}'}

    # 3A. 1ª cobrança: N1 falha autocura -> cria card KAN-901 na Esteira (status=em_esteira, ZERO delegações N2!)
    rc1 = socrates.rodar_ciclo(
        kpis_override=kpis_fake, usar_llm=True, pedir=pedir_ru,
        executar_olimpo=lambda k, p: olimpo.responder_socrates(k, p, jira=jf),
    )
    assert rc1["ok"] is True and rc1["interrogatorios"][0]["status"] == "em_esteira"
    assert rc1["interrogatorios"][0]["delegacao_id"] is None
    assert len(jf.criados) == 1
    assert atlas.listar_delegacoes(origem="hermes") == []

    # 3B. 2ª cobrança enquanto KAN-901 ainda está rodando na Esteira -> continua aguardando Esteira, NÃO cria card duplicado nem delega ao N2!
    # 23/12: sem novidade ele só volta depois da espera
    db.execute("UPDATE socrates_interrogatorios SET criado_em = criado_em - ?", (socrates.ANDAMENTO_APOS_S + 1,))
    rc2 = socrates.rodar_ciclo(
        kpis_override=kpis_fake, usar_llm=False,
        executar_olimpo=lambda k, p: olimpo.responder_socrates(k, p, jira=jf),
    )
    assert rc2["interrogatorios"][0]["status"] == "em_esteira"
    assert len(jf.criados) == 1
    assert atlas.listar_delegacoes(origem="hermes") == []

    # 3C. Esteira FALHOU no card KAN-901 -> 3ª cobrança: AGORA SIM Hermes cobra seu Parceiro N2 (Apolo)!
    db.execute("UPDATE semideuses_milagres SET status='falhou' WHERE card_key='KAN-901'")
    db.execute("UPDATE socrates_interrogatorios SET criado_em = criado_em - ?", (socrates.ANDAMENTO_APOS_S + 1,))
    rc3 = socrates.rodar_ciclo(
        kpis_override=kpis_fake, usar_llm=False,
        executar_olimpo=lambda k, p: olimpo.responder_socrates(k, p, jira=jf),
    )
    it = rc3["interrogatorios"][0]
    assert it["veredito"] == "RUIM"
    assert it["status"] == "cobrado_n2"
    assert "Apolo" in (it["cobranca_n2"] or "") and "KAN-901" in (it["cobranca_n2"] or "")
    assert it["delegacao_id"] is not None
    assert len(socrates.listar_interrogatorios()) >= 3
    assert any(d["origem"] == "hermes" and "KAN-901" in d["acao_pedida"] for d in atlas.listar_delegacoes(origem="hermes"))

    # 4. Rotas HTTP de Sócrates, visibilidade no Olimpo e roteamento pelo Olimpo
    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}
    assert cl.get("/v1/socrates/interrogatorios").status_code == 200
    assert cl.post("/v1/admin/socrates/interrogar").status_code == 401
    r_ol_st = cl.get("/v1/olimpo/status")
    assert r_ol_st.status_code == 200 and len(r_ol_st.json()["interrogatorios_socrates"]) >= 1
    assert "Questionários do Sócrates" in Path(main.PANEL).read_text(encoding="utf-8")
    monkeypatch.setattr(socrates, "rodar_ciclo", lambda: {"ok": True, "acoes": []})
    r_ol = cl.post("/v1/admin/olimpo/comando", headers=hdr, json={"mensagem": "sócrates cobrar métricas agora", "canal": "openbot"})
    assert r_ol.status_code == 200 and r_ol.json()["acao"] == "rodar_guardiao" and r_ol.json()["destino"] == "socrates"
    assert "No que cada LLM é boa" in Path(main.PANEL).read_text(encoding="utf-8")


def test_arsenal_nomes_unicos_e_cadeia_prometeu_cerbero_hestia():
    from gateway import cerbero, hestia

    # 1. Nomes de armas 100% únicos (ZERO repetição entre modelos diferentes!)
    modelos = [
        "phi4:14b", "qwen2.5-coder:14b", "qwen2.5-coder:7b", "qwen2.5-coder:3b",
        "qwen2.5-coder:1.5b", "yi-coder:9b", "gemma2:9b", "opencoder:8b",
        "llama3.1:8b", "codegemma:7b", "meu-modelo-alfa:7b", "meu-modelo-beta:7b",
    ]
    nomes = [arsenal.descrever_arma(m)["nome"] for m in modelos]
    assert len(nomes) == len(set(nomes)), f"Nomes repetidos encontrados: {nomes}"
    assert arsenal.descrever_arma("phi4:14b")["nome"] != arsenal.descrever_arma("qwen2.5-coder:14b")["nome"]

    # 2. Cadeia amarrada com sucesso: Prometeu -> Cérbero -> Héstia libera SSD -> Cérbero libera RAM -> pull na Fila de IA
    pulled = []
    aliviou = []
    r_ok = cerbero.preparar_e_instalar_arma(
        "qwen2.5-coder:1.5b",
        solicitante="prometeu:socrates",
        tamanho_gb=1.0,
        instalados_override=["phi4:14b"],
        hestia_fn=lambda mod, tam: hestia.garantir_espaco_para_arma(mod, tam, livre_override=8.0, limpar_fn=lambda p: 8.0),
        aliviar_fn=lambda: (aliviou.append(1) or 1),
        pull_fn=lambda mod: (pulled.append(mod) or (True, "ok")),
        sincrono=True,
    )
    assert r_ok["ok"] is True and r_ok["status"] == "instalada"
    assert pulled == ["qwen2.5-coder:1.5b"] and len(aliviou) == 1
    assert any("Héstia" in step for step in r_ok["cadeia"])

    # 3. Cadeia bloqueada com segurança quando Héstia não consegue espaço suficiente no SSD
    pulled2 = []
    r_no = cerbero.preparar_e_instalar_arma(
        "qwen2.5-coder:7b",
        solicitante="prometeu:atlas",
        tamanho_gb=4.5,
        instalados_override=["phi4:14b"],
        hestia_fn=lambda mod, tam: hestia.garantir_espaco_para_arma(mod, tam, livre_override=5.0, limpar_fn=lambda p: 0.5),
        pull_fn=lambda mod: (pulled2.append(mod) or (True, "ok")),
        sincrono=True,
    )
    assert r_no["ok"] is False and r_no["status"] == "sem_espaco_ssd"
    assert pulled2 == []


def test_dedup_delegacoes_backup_vazio_e_latencia_audit(tmp_path, monkeypatch):
    import subprocess
    from gateway import audit, backup

    # 1. Deduplicação por (origem, alvo) mesmo quando números no título mudam a cada 30s
    d1 = atlas.criar_delegacao(
        alvo="cerbero:memoria",
        titulo="Pressão crítica de RAM/Swap no Mac (9.9 GB livres · 7.3 GB swap)",
        acao_pedida="Ação 1",
        origem="cerbero",
    )
    d2 = atlas.criar_delegacao(
        alvo="cerbero:memoria",
        titulo="Pressão crítica de RAM/Swap no Mac (9.8 GB livres · 7.4 GB swap)",
        acao_pedida="Ação 2 atualizada",
        origem="cerbero",
    )
    assert d1["duplicada"] is False
    assert d2["duplicada"] is True and d2["delegacao_id"] == d1["delegacao_id"]
    abertas = [x for x in atlas.listar_delegacoes(origem="cerbero") if x["alvo"] == "cerbero:memoria" and x["status"] == "pendente"]
    assert len(abertas) == 1
    assert "9.8 GB" in abertas[0]["titulo"] and abertas[0]["acao_pedida"] == "Ação 2 atualizada"

    # 2. backup._conferir aceita dump válido de banco vazio (sem TABLE, mas com Archive created / SCHEMA)
    fake_dump = tmp_path / "pilulas_db.dump"
    fake_dump.write_bytes(b"PGDMP")
    monkeypatch.setattr(
        backup.subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(
            a[0], 0, stdout=";\n; Archive created at 2026-12-14\n; TOC Entries: 2\n2; 2615 2200 SCHEMA - public felipeflose\n", stderr=""
        ),
    )
    assert backup._conferir(fake_dump) is True

    # 3. audit.resumo_janela calcula latência ponderada sem contaminar HTTP/catálogo com inferência LLM de 35s
    audit.record("http", "GET /health", status="ok", latency_ms=20)
    audit.record("http", "GET /v1/apps", status="ok", latency_ms=40)
    audit.record("ai", "generate", status="ok", latency_ms=35000)
    res = audit.resumo_janela(horas=1)
    assert res["latencia_media_ms"] < 500.0
    assert res["latencia_ai_ms"] >= 30000.0


def test_hestia_volume_externo_modelos_ollama(tmp_path):
    from gateway import hestia

    # 1. Volume externo montado com 53 GB livres libera arma leve/média sem travar pelo SSD interno
    r_ok = hestia.garantir_espaco_para_arma(
        "qwen2.5-coder:7b",
        4.7,
        volume_override={"caminho": "/Volumes/Opa/ollama_models", "externo": True, "montado": True, "livre_gb": 53.0, "total_gb": 57.0},
    )
    assert r_ok["ok"] is True and r_ok["externo"] is True and "/Volumes/Opa" in r_ok["detalhe"]

    # 2. Volume externo quase cheio bloqueia com mensagem clara
    r_cheio = hestia.garantir_espaco_para_arma(
        "qwen2.5-coder:7b",
        4.7,
        volume_override={"caminho": "/Volumes/Opa/ollama_models", "externo": True, "montado": True, "livre_gb": 2.0, "total_gb": 57.0},
    )
    assert r_cheio["ok"] is False and r_cheio["externo"] is True

    # 3. Symlink quebrado (pen-drive desconectado) é detectado com segurança
    link = tmp_path / "models_link"
    link.symlink_to(tmp_path / "nao_existe_pendrive")
    info = hestia.espaco_modelos_ollama(link)
    assert info["externo"] is True and info["montado"] is False
    r_desm = hestia.garantir_espaco_para_arma("qwen2.5-coder:1.5b", 1.0, volume_override=info)
    assert r_desm["ok"] is False and "não está montado" in r_desm["detalhe"]


def test_prometeu_autonomia_equipa_arsenal_e_avalia_arena():
    from gateway import arena_prometeu, db, prometeu
    from tests.test_hestia_honesta import _prova

    # Arma nova só é baixada quando as instaladas já têm as 6 provas (22/12/2026)
    _prova("phi4:14b", list(arena_prometeu.FUNCOES))

    # 1. Quando falta arma essencial (começando pela menor: 0.5B para Sócrates!), Prometeu instala sozinho via Cérbero→Héstia→Fila
    pedidos = []
    r1 = prometeu.garantir_arsenal_autonomo(
        instalados_override=["phi4:14b"],
        baixando_override=[],
        instalar_fn=lambda mod, **kw: (pedidos.append((mod, kw.get("solicitante"))) or {"ok": True, "status": "instalando", "cadeia": ["Héstia ok"]}),
    )
    assert r1["ok"] is True and r1["model"] == "qwen2.5:0.5b"
    assert pedidos == [("qwen2.5:0.5b", "prometeu:autonomo:juiz_kpi")]

    # 2. Se já há download em andamento, NÃO empilha segundo pull
    r2 = prometeu.garantir_arsenal_autonomo(
        instalados_override=["phi4:14b"],
        baixando_override=["qwen2.5:0.5b"],
        instalar_fn=lambda mod, **kw: (_ for _ in ()).throw(AssertionError("não deveria iniciar 2º download")),
    )
    assert r2["status"] == "download_em_andamento"

    # 3. Com 0.5b, 1.5b e 14b instalados, pede sozinho a Espada 7B (qwen2.5-coder:7b)
    for m in ("qwen2.5:0.5b", "qwen2.5-coder:1.5b"):
        _prova(m, list(arena_prometeu.FUNCOES))
    pedidos3 = []
    r3 = prometeu.garantir_arsenal_autonomo(
        instalados_override=["phi4:14b", "qwen2.5:0.5b", "qwen2.5-coder:1.5b"],
        baixando_override=[],
        instalar_fn=lambda mod, **kw: (pedidos3.append(mod) or {"ok": True, "status": "instalando", "cadeia": ["Opa 50GB ok"]}),
    )
    assert r3["ok"] is True and r3["model"] == "qwen2.5-coder:7b" and pedidos3 == ["qwen2.5-coder:7b"]

    # 4. Com arsenal essencial completo e fila livre, dispara Arena automaticamente em arma ainda não medida
    db.execute("DELETE FROM prometeu_provas")
    avaliados = []
    r4 = prometeu.garantir_arsenal_autonomo(
        instalados_override=["phi4:14b", "qwen2.5:0.5b", "qwen2.5-coder:1.5b", "qwen2.5-coder:7b"],
        baixando_override=[],
        fila_livre_override=True,
        avaliar_fn=lambda mod: avaliados.append(mod),
    )
    assert r4["status"] == "avaliando_arena" and len(avaliados) == 1


def test_prometeu_entrega_armas_boas_por_tarefa_e_rejeita_50pct():
    from gateway import arena_prometeu, prometeu

    # Insere notas na Arena: 14B ruim (50%) em triagem_json, 1.5B excelente (100%) em triagem_json, phi4 excelente (100%) em sdd_spec
    now = 1797280000.0
    for mod, fn, nota, lat in (
        ("phi4:14b", "triagem_json", 50.0, 18.0),
        ("qwen2.5-coder:1.5b", "triagem_json", 100.0, 2.1),
        ("phi4:14b", "sdd_spec", 100.0, 42.0),
        ("qwen2.5-coder:14b", "sdd_spec", 0.0, 38.0),
    ):
        db.garantir_modelo(mod)
        db.execute(
            "INSERT OR REPLACE INTO prometeu_provas(model, funcao, nota_pct, acertos, total, latencia_s, json_ok_pct, medido_em) "
            "VALUES(?, ?, ?, 2, 2, ?, 100.0, ?)",
            (mod, fn, nota, lat, now),
        )

    # 1. Para triagem_json, Prometeu rejeita 14B de 50% e entrega 1.5B (100%, leve!)
    r_tri = prometeu.escolher_arma_para_tarefa("triagem_json", instalados=["phi4:14b", "qwen2.5-coder:1.5b"])
    assert r_tri["model"] == "qwen2.5-coder:1.5b" and r_tri["qualidade"] == "boa" and r_tri["nota_arena_pct"] == 100.0

    # 2. Se só tem 14B com 50% em triagem_json, NÃO aprova 50% como arma boa!
    melhor_so_14b = arena_prometeu.melhor_modelo_para_funcao("triagem_json", instalados=["phi4:14b"])
    assert melhor_so_14b is None

    # 3. Para sdd_spec, Prometeu entrega phi4:14b (100%) e jamais qwen2.5-coder:14b (0%)
    r_sdd = prometeu.escolher_arma_para_tarefa("sdd_spec", instalados=["phi4:14b", "qwen2.5-coder:14b"])
    assert r_sdd["model"] == "phi4:14b" and r_sdd["qualidade"] == "boa"

    # 4. Rota HTTP /v1/prometeu/arma-para-tarefa responde 200
    cl = TestClient(main.app)
    resp = cl.get("/v1/prometeu/arma-para-tarefa?funcao=sdd_spec")
    assert resp.status_code == 200 and resp.json()["funcao"] == "sdd_spec" and resp.json()["model"]


def test_rede_viva_agentes_na_arquitetura_e_provocacao_prometeu():
    from gateway import arquimedes, prometeu, socrates

    # 1. Sócrates SEM LIMITE: cobra 100% de todos os KPIs fora da meta num único ciclo (ex.: 15 de 15!)
    assert socrates.MAX_COBRANCAS_POR_CICLO == 0
    assert socrates.INTERVALO_PADRAO <= 60
    kpis_15 = {
        "total_kpis": 15, "bons": 0, "atencao": 5, "ruins": 10, "nota_kpis_pct": 0.0,
        "kpis": [
            {"kpi_id": f"ag{i}:kpi{i}", "kpi_nome": f"KPI #{i}", "alvo_agente": "cerbero", "app": None,
             "valor": "0%", "meta": ">= 80%", "detalhe": "fora", "ok": False,
             "severidade": "critica" if i < 10 else "atencao", "veredito_obj": "RUIM" if i < 10 else "ATENCAO"}
            for i in range(15)
        ],
    }
    cobrados = []
    rc_all = socrates.rodar_ciclo(
        kpis_override=kpis_15, usar_llm=False,
        executar_olimpo=lambda k, p: (cobrados.append(k["kpi_id"]) or {"resposta_olimpo": "ok", "acao_n1": "ok", "cobranca_n2": "", "delegacao_id": None, "status": "em_ajuste"}),
    )
    assert rc_all["ok"] is True and len(cobrados) == 15 and len(rc_all["interrogatorios"]) == 15
    assert socrates.PRIORIDADE_FILA == 5 and socrates.MAX_MODELO_SOCRATES_GB <= 3.0

    # 1B. Quando 100% dos KPIs estão OK, Sócrates fica em paz (0 cobranças!)
    kpis_ok = {"total_kpis": 5, "bons": 5, "atencao": 0, "ruins": 0, "nota_kpis_pct": 100.0, "kpis": [{"kpi_id": "a", "ok": True, "veredito_obj": "BOM"}]}
    rc_ok = socrates.rodar_ciclo(kpis_override=kpis_ok, usar_llm=False)
    assert rc_ok["ok"] is True and rc_ok["interrogatorios"] == []

    # 2. Odisseu provoca Prometeu quando precisa de arma melhor -> dispara cadeia Prometeu -> Cérbero -> Héstia
    pedidos = []
    r_prov = prometeu.provocar_arma(
        "odisseu",
        "falha ao refinar card KAN-999",
        forcar=True,
        instalar_fn=lambda mod, **kw: (pedidos.append(mod) or {"ok": True, "status": "instalando", "cadeia": ["Opa ok"]}),
    )
    assert r_prov["ok"] is True and r_prov["agente"] == "odisseu" and r_prov["funcao"] == "sdd_spec"

    # 3. /v1/arquitetura entrega rede_agentes completa (16 nós e 14 ligações) e panel.html renderiza a Rede Viva
    cl = TestClient(main.app)
    r_arq = cl.get("/v1/arquitetura")
    assert r_arq.status_code == 200
    rede = r_arq.json().get("rede_agentes") or {}
    assert rede.get("total_nos") == 16 and rede.get("total_ligacoes") == 14
    pares = {(l["de"], l["para"]) for l in rede.get("ligacoes") or []}
    for par in (("socrates", "olimpo"), ("olimpo", "semideuses"), ("semideuses", "odisseu"), ("odisseu", "prometeu"), ("prometeu", "cerbero"), ("cerbero", "hestia"), ("atlas", "conselho_n2")):
        assert par in pares

    html = Path(main.PANEL).read_text(encoding="utf-8")
    assert "Rede Viva dos Agentes" in html
    assert "Rede de Agentes" in html
    assert html.count("\nstart();\n") == 1
    assert html.rstrip().endswith("</html>")


def test_socrates_questiona_modelos_disponiveis_notas_baixas_e_historico_prometeu():
    import time
    from gateway import prometeu, socrates

    now = time.time()
    # 1. Modelo instalado com nota baixa (50%) em triagem_json e faltando provas nas demais funções
    db.garantir_modelo("phi4:14b")
    db.execute(
        "INSERT OR REPLACE INTO prometeu_provas(model, funcao, nota_pct, acertos, total, latencia_s, json_ok_pct, medido_em) "
        "VALUES('phi4:14b', 'triagem_json', 50.0, 1, 2, 18.0, 100.0, ?)",
        (now,),
    )
    # 2. Histórico antigo de falhas em ai_tasks (6 tarefas: apenas 2 completed -> 33.3%)
    for i in range(6):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, kind, model, status, priority, created_at, finished_at) "
            "VALUES(?, 'admin', 'atlas', 'generate', 'phi4:14b', ?, 2, ?, ?)",
            (f"hist_soc_{i}", "completed" if i < 2 else "failed", now - 3600 * (i + 1), now - 3500 * (i + 1)),
        )
    # 3. Modelo disponível no catálogo que ainda não virou arma instalada
    db.garantir_modelo("gemma4:e4b")
    db.execute(
        "INSERT OR REPLACE INTO model_cards(model, card, aptidao, versao_bateria, medido_em) VALUES('gemma4:e4b', '{}', 'liberado', 1, ?)",
        (now,),
    )

    kpis_mod = socrates.coletar_kpis_modelos_arsenal(instalados_override=["phi4:14b"], agora=now)
    tipos = {k["tipo_modelo_kpi"] for k in kpis_mod}
    assert "modelo_sem_prova" in tipos
    assert "arma_nota_baixa" in tipos
    assert "modelo_historico" in tipos
    assert "modelo_nao_arma" in tipos

    # Prometeu responde autonomamente às cobranças de Sócrates (sem erro e sem precisar abrir card de código)
    avaliados = []
    instalados_req = []
    for k in kpis_mod:
        r = prometeu.responder_socrates_modelo(
            k,
            k["pergunta_custom"],
            avaliar_fn=lambda m: avaliados.append(m),
            instalar_fn=lambda m, **kw: (instalados_req.append(m) or {"ok": True, "status": "instalando"}),
        )
        assert r["acao_n1"] and r["delegacao_id"] is None
    assert "phi4:14b" in avaliados
    assert any(m in instalados_req for m in ("qwen2.5:0.5b", "gemma4:e4b"))


def test_pagina_tempo_real_e_todas_metricas_explicadas():
    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}

    # 1. Endpoint público e autenticado + redirect /ao-vivo
    r_pub = cl.get("/v1/tempo-real?limit=25")
    assert r_pub.status_code == 200
    body = r_pub.json()
    assert "pulso" in body and "agentes_agora" in body and "metricas" in body and "timeline" in body
    assert len(body["metricas"]) >= 15

    # 2. TODA métrica precisa trazer explicação clara (o_que_e, por_que_importa, quem_age)
    for m in body["metricas"]:
        assert len(m.get("o_que_e") or "") >= 15, f"Falta o_que_e em {m['id']}"
        assert len(m.get("por_que_importa") or "") >= 15, f"Falta por_que_importa em {m['id']}"
        assert len(m.get("quem_age") or "") >= 10, f"Falta quem_age em {m['id']}"

    assert cl.get("/v1/admin/tempo-real").status_code == 401
    assert cl.get("/v1/admin/tempo-real", headers=hdr).status_code == 200
    r_red = cl.get("/ao-vivo", follow_redirects=False)
    assert r_red.status_code in (302, 307) and "/#aovivo" in r_red.headers.get("location", "")

    # 3. panel.html tem a aba 📡 Ao Vivo e invariantes preservadas
    html = Path(main.PANEL).read_text(encoding="utf-8")
    assert '["aovivo","📡 Ao Vivo"]' in html
    assert "Central em Tempo Real" in html
    assert "Todas as Métricas Explicadas" in html
    assert html.count("\nstart();\n") == 1
    assert html.rstrip().endswith("</html>")


def test_audit_resumo_janela_ignora_wrappers_http_bloqueantes():
    """Wrappers HTTP síncronos (/v1/ai/*, /v1/disk/*, /v1/mem/*) não podem distorcer latencia_media_ms da API."""
    from gateway import audit
    audit.record("http", "GET /health", status="ok", latency_ms=20)
    audit.record("http", "POST /v1/ai/generate", status="ok", latency_ms=140000)
    audit.record("http", "POST /v1/disk/ensure", status="ok", latency_ms=55000)
    audit.record("http", "POST /v1/mem/lease", status="ok", latency_ms=70000)
    res = audit.resumo_janela(horas=1)
    assert res["latencia_media_ms"] == 20.0


def test_argos_respeita_intent_stop(monkeypatch):
    """App parada intencionalmente (intent_stop:<app>=true) não conta como parada nem gera delegação."""
    monkeypatch.setattr(
        argos.registry,
        "all_apps",
        lambda: [{"name": "falador", "status": "active", "manifest": {"processes": [{"label": "com.flose.falador"}]}}],
    )
    monkeypatch.setattr(argos.procs, "app_health", lambda a: {"running": False, "items": [{"label": "com.flose.falador", "running": False}]})
    db.kv_set("intent_stop:falador", True)
    r = argos.rodar_ciclo(permitir_restart=False)
    assert r["ok"] is True
    assert r["saude"]["apps_paradas"] == []
    assert atlas.listar_delegacoes(origem="argos") == []


def test_audit_resumo_janela_ignora_model_delete_denied_e_recuperacao_fecha_delegacoes(monkeypatch):
    """model_delete_denied não infla negados; mnemosine, argos e hermes fecham/reenfileiram ao recuperar."""
    from gateway import audit, hermes, whatsapp
    audit.record("ai", "model_delete_denied", target="phi4:14b", status="denied", error="modelo base protegido")
    audit.record("http", "GET /v1/admin/panteao", status="denied", error="401")
    res = audit.resumo_janela(horas=1)
    assert res["negados"] == 1
    assert res["negados_protecao"] == 1

    # Mnemosine fecha delegação quando OpenMetadata volta e catálogo fica completo
    d_om = atlas.criar_delegacao(alvo="mnemosine:openmetadata", titulo="OM fora", acao_pedida="x", origem="mnemosine")
    d_cob = atlas.criar_delegacao(alvo="mnemosine:cobertura_incompleta", titulo="Lacuna", acao_pedida="x", origem="mnemosine")
    monkeypatch.setattr(mnemosine.catalog, "auditar_cobertura_real", lambda **k: {"cobertura_total_pct": 100.0, "cobertura_tabelas_pct": 100.0, "tabelas_pg_total": 5, "tabelas_no_om": 5, "bancos_pg_total": 1, "bancos_completos_om": 1, "glossario_omega_ok": True, "tudo_no_catalogo": True})
    mnemosine.rodar_ciclo(om_override=(True, "2.0.8"), sync_fn=lambda a: (True, ""))
    # Note: auditar_cobertura_real só roda quando om_override is None, então testamos om_online=True fechando mnemosine:openmetadata
    assert db.one("SELECT status FROM atlas_delegacoes WHERE delegacao_id=?", (d_om["delegacao_id"],))["status"] == "concluida"
    assert db.one("SELECT status FROM atlas_delegacoes WHERE delegacao_id=?", (d_cob["delegacao_id"],))["status"] == "concluida"

    # Argos fecha delegação quando app volta online ou em intent_stop
    d_arg = atlas.criar_delegacao(alvo="argos:investigador", titulo="Parada", acao_pedida="x", app="investigador", origem="argos")
    argos.rodar_ciclo(apps_override=[{"name": "investigador", "status": "active", "running": True, "processes": [{"running": True}], "intent_stop": False}])
    assert db.one("SELECT status FROM atlas_delegacoes WHERE delegacao_id=?", (d_arg["delegacao_id"],))["status"] == "concluida"

    # Hermes reenfileira webhook dead quando app está online e erro era Connection refused
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('investigador', '{}', 'active', 0, 0)")
    agora = time.time()
    db.execute(
        "INSERT INTO webhook_queue(event_id, app, url, body, message_id, chat_jid, status, attempts, next_at, last_error, created_at, updated_at) "
        "VALUES('wh_dead_1', 'investigador', 'http://127.0.0.1:8020/webhook/gateway', '{\"ok\":1}', 'm1', 'g@g.us', 'dead', 8, ?, '[Errno 61] Connection refused', ?, ?)",
        (agora - 60, agora - 120, agora - 60),
    )
    monkeypatch.setattr(hermes.procs, "is_running", lambda p: True, raising=False)
    monkeypatch.setattr(hermes.registry, "all_apps", lambda: [{"name": "investigador", "status": "active", "manifest": {"processes": [{"label": "com.flose.investigador"}]}}])
    d_wh = atlas.criar_delegacao(alvo="hermes:webhooks", titulo="WH", acao_pedida="x", origem="hermes")
    rh = hermes.rodar_ciclo(agora=agora)
    assert rh["saude"]["wh_falhos"] == 0
    assert db.one("SELECT status FROM webhook_queue WHERE event_id='wh_dead_1'")["status"] == "pending"
    assert db.one("SELECT status FROM atlas_delegacoes WHERE delegacao_id=?", (d_wh["delegacao_id"],))["status"] == "concluida"


def test_card_de_kpi_de_app_usa_arquivo_real_da_pasta_dela(tmp_path):
    """22/12/2026: chamava função que não existe e o ciclo inteiro do Sócrates morria no primeiro KPI de app."""
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "main.py").write_text("# app\n", encoding="utf-8")
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES('demoapp', ?, 'active', 0, 0)",
        (json.dumps({"jira_epic": "KAN-1", "sdlc": {"pasta": str(tmp_path), "testes": "pytest -q"}}),),
    )
    descs = []

    class Jira:
        def criar(self, epico, tit, desc, labels):
            descs.append(desc)
            return "KAN-950"

    kpi = {"kpi_id": "semideus:demoapp:erros", "kpi_nome": "Erros da app", "valor": "9%", "meta": "<= 1%", "detalhe": "ver `app/main.py`"}
    cod, ck, _ = olimpo._tentar_card_esteira(kpi, "semideus", "demoapp", "nada", jira=Jira())
    assert (cod, ck) == ("criou_card", "KAN-950") and "Arquivos: app/main.py" in descs[0]
    vago = {**kpi, "kpi_id": "semideus:demoapp:entrega", "detalhe": "0/1 concluídos"}
    cod, ck, _ = olimpo._tentar_card_esteira(vago, "semideus", "demoapp", "nada", jira=Jira())
    assert (cod, ck) == ("sem_arquivo", None)                # sem arquivo citado não nasce card: vai para o diagnóstico
    demeter = {"kpi_id": "demeter:x", "kpi_nome": "x", "alvo_agente": "demeter", "valor": "1", "meta": "0"}
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES('gateway', ?, 'active', 0, 0)",
        (json.dumps({"jira_epic": "KAN-1", "sdlc": {"pasta": str(tmp_path), "testes": "pytest -q"}}),),
    )
    olimpo._tentar_card_esteira(demeter, "demeter", "gateway", "nada", jira=Jira())
    assert "Arquivos: gateway/demeter.py\n" in descs.pop()   # 1 arquivo principal
    kpi_mac = {"kpi_id": "semideus:mac-mini:swap_gb", "kpi_nome": "Swap", "valor": "5.7", "meta": "<= 4.5"}
    assert olimpo._tentar_card_esteira(kpi_mac, "semideus", "mac-mini", "nada", jira=Jira())[0] == "infra_direto_n2"
    assert len(descs) == 1                                   # memória do Mac não vira card de código
