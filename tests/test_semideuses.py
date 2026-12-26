"""Testes dos Semideuses: catálogo mitológico, chat via fila de IA P1, auditoria Odisseu, Milagre no Jira, API e HTML."""
from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from gateway import db, main, sdlc_metricas, semideuses


def _registrar_app_sdlc(tmp_path: Path, nome: str = "falador", epico: str = "KAN-122", status: str = "active") -> Path:
    repo = tmp_path / nome
    repo.mkdir(exist_ok=True)
    (repo / "AGENTS.md").write_text("# Regras do projeto\nSempre usar a fila do Gateway.\n", encoding="utf-8")
    (repo / "core").mkdir(exist_ok=True)
    (repo / "core" / "audio.py").write_text("def medir():\n    return 1\n", encoding="utf-8")
    manifest = {
        "name": nome,
        "description": f"Projeto {nome}",
        "owner": "felipe",
        "jira_epic": epico,
        "sdlc": {"pasta": str(repo), "testes": "pytest -q tests/test_audio.py"},
    }
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, ?, 0, 0)",
        (nome, json.dumps(manifest), status),
    )
    return repo


def test_catalogo_6_semideuses_e_fallback():
    assert set(semideuses.SEMIDEUSES) == {"falador", "investigador", "pilulas", "obsidian-graph", "gateway", "mac-mini"}
    nomes = {k: v["nome"] for k, v in semideuses.SEMIDEUSES.items()}
    assert nomes == {
        "falador": "Orfeu",
        "investigador": "Perseu",
        "pilulas": "Pégaso",
        "obsidian-graph": "Dédalo",
        "gateway": "Quíron",
        "mac-mini": "Talos",
    }
    for info in semideuses.SEMIDEUSES.values():
        assert len(info["filiacao"]) > 10
        assert len(info["historia"]) > 40
        assert len(info["visual_animacao"]) > 30
        assert len(info["exemplos_prece"]) >= 2

    fb = semideuses.info_semideus("meu-novo-app")
    assert fb["app"] == "meu-novo-app"
    assert "Meu Novo App" in fb["nome"]


def test_conversar_usa_fila_p1_pre_audita_no_odisseu_e_salva_historico(tmp_path):
    _registrar_app_sdlc(tmp_path, "falador", "KAN-122")

    chamadas = []

    def pedir_fake(agente, prompt, titulo, *, prioridade=None, timeout=300, **kw):
        chamadas.append({"agente": agente, "prompt": prompt, "titulo": titulo, "prioridade": prioridade})
        card_desc = (
            "Pedido: Medir tempo do áudio\n"
            "Spec: card\n"
            "Nível: 1\n"
            "Arquivos: core/audio.py, tests/test_audio.py (novo)\n"
            "Aceite: pytest -q tests/test_audio.py\n\n"
            "O QUE:\nMedir a duração do áudio gerado.\n\n"
            "ASSINATURA:\nmedir() -> float\n\n"
            "EXEMPLOS:\nmedir() -> 1.0\n\n"
            "CASOS-LIMITE:\nArquivo vazio retorna 0.0.\n\n"
            "PASSOS:\n1. Atualizar core/audio.py\n2. Rodar pytest\n\n"
            "NÃO FAÇA:\n- Não mexer fora de core/audio.py"
        )
        return {
            "ok": True,
            "model": "qwen2.5-coder:14b",
            "task_id": "tsk_semi_1",
            "response": json.dumps({
                "resposta": "Entendi! Montei o card SDD pronto para o Odisseu aprovar.",
                "pronto_para_card": True,
                "card": {"titulo": "Medir tempo do áudio no Falador", "descricao": card_desc},
            }),
        }

    r = semideuses.conversar("falador", "quero medir o tempo do áudio", pedir=pedir_fake)
    assert r["ok"] is True
    assert r["semideus"] == "Orfeu"
    assert len(chamadas) == 1
    assert chamadas[0]["agente"] == "semideus"
    assert chamadas[0]["prioridade"] == 1
    assert "core/audio.py" in chamadas[0]["prompt"]
    assert "AGENTS.md" in chamadas[0]["prompt"]

    assert r["rascunho"] is not None
    assert r["rascunho"]["nota_odisseu"] == 100
    assert r["rascunho"]["pronto_odisseu"] is True
    assert r["rascunho"]["problemas"] == []
    assert len(r["historico"]) == 2
    assert r["historico"][0]["papel"] == "user"
    assert r["historico"][1]["papel"] == "assistant"

    # Limpar chat remove mensagens da app
    semideuses.limpar_chat("falador")
    assert semideuses.historico_chat("falador") == []


def test_pedir_milagre_cria_card_no_jira_sincroniza_esteira_e_metricas_prometheus(tmp_path):
    _registrar_app_sdlc(tmp_path, "gateway", "KAN-1", status="sistema")

    criados = []

    class JiraFake:
        def criar(self, epico, titulo, descricao, labels):
            criados.append({"epico": epico, "titulo": titulo, "descricao": descricao, "labels": labels})
            return "KAN-999"

    desc = (
        "Pedido: Criar teste simples\n"
        "Spec: card\n"
        "Nível: 1\n"
        "Arquivos: core/audio.py, tests/test_audio.py (novo)\n"
        "Aceite: pytest -q tests/test_audio.py\n\n"
        "O QUE:\nGarantir retorno numérico.\n\n"
        "PASSOS:\n1. Validar core/audio.py\n\n"
        "NÃO FAÇA:\n- Não alterar outras tabelas"
    )
    res = semideuses.pedir_milagre("gateway", "Teste simples no Gateway", desc, jira=JiraFake())
    assert res["ok"] is True
    assert res["card_key"] == "KAN-999"
    assert res["semideus"] == "Quíron"
    assert res["nota_odisseu"] == 100
    assert criados[0]["epico"] == "KAN-1"
    assert criados[0]["labels"] == ["gateway", "sdlc", "pronto-para-ia"]

    # Antes da esteira: enviado_jira
    mils = semideuses.listar_milagres(app="gateway")
    assert len(mils) == 1 and mils[0]["status"] == "enviado_jira"

    # Simula execução concluída na esteira SDLC -> status sincroniza para concluido
    db.kv_set("sdlc_execucoes", [{"key": "KAN-999", "app": "gateway", "status": "aplicado", "quando": time.time()}])
    mils2 = semideuses.listar_milagres(app="gateway")
    assert mils2[0]["status"] == "concluido"

    met = semideuses.metricas_controle("gateway")
    assert met["milagres_total"] == 1
    assert met["concluidos"] == 1
    assert met["aprovados_odisseu_pct"] == 100.0
    assert met["concluidos_esteira_pct"] == 100.0

    prom = sdlc_metricas.exportar_prometheus()
    assert "semideuses_milagres_total 1" in prom
    assert "semideuses_concluidos_esteira_pct 100.0" in prom


def test_api_semideuses_panteao_e_aba_html(tmp_path, monkeypatch):
    _registrar_app_sdlc(tmp_path, "falador", "KAN-122")
    monkeypatch.setattr(semideuses.panteao, "pedir_llm", lambda *a, **kw: {
        "ok": True, "model": "qwen2.5-coder:14b", "task_id": "t1",
        "response": json.dumps({"resposta": "Pode detalhar o comportamento?", "pronto_para_card": False}),
    })

    c = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}

    # Público funciona (para futura animação) e Panteão inclui semideuses
    r_pub = c.get("/v1/semideuses")
    assert r_pub.status_code == 200
    assert any(s["app"] == "falador" and s["nome"] == "Orfeu" for s in r_pub.json()["semideuses"])

    r_pan = c.get("/v1/panteao")
    assert r_pan.status_code == 200
    assert "semideuses" in r_pan.json()
    assert r_pan.json()["resumo_global"]["total_semideuses"] >= 1

    # Admin exige token
    assert c.get("/v1/admin/semideuses").status_code == 401
    assert c.get("/v1/admin/semideuses/falador", headers=hdr).status_code == 200

    # Chat via API
    r_chat = c.post("/v1/admin/semideuses/falador/chat", headers=hdr, json={"mensagem": "tenho uma ideia vaga"})
    assert r_chat.status_code == 200
    assert r_chat.json()["ok"] is True
    assert "detalhar" in r_chat.json()["resposta"]

    # Painel HTML tem a aba e handlers
    html = Path(main.PANEL).read_text(encoding="utf-8")
    assert "⚔️ Semideuses" in html
    assert "async semideuses(v){" in html
    assert "/v1/admin/semideuses" in html
    assert "semideusEnviarMilagre" in html


def test_api_meu_semideus_por_app_e_endpoint_gateway(tmp_path, monkeypatch):
    from gateway import registry
    repo = tmp_path / "falador"
    repo.mkdir()
    (repo / "core.py").write_text("x = 1\n", encoding="utf-8")
    _, app_token = registry.register({
        "name": "falador",
        "description": "Falador",
        "owner": "felipe",
        "jira_epic": "KAN-122",
        "sdlc": {"pasta": str(repo), "testes": "pytest -q"},
    })
    _registrar_app_sdlc(tmp_path, "gateway", "KAN-1", status="sistema")
    monkeypatch.setattr(semideuses.panteao, "pedir_llm", lambda *a, **kw: {
        "ok": True, "model": "qwen2.5-coder:14b", "task_id": "t2",
        "response": json.dumps({"resposta": "Olá do Orfeu!", "pronto_para_card": False}),
    })

    c = TestClient(main.app)
    app_hdr = {"Authorization": f"Bearer {app_token}"}

    # Sem token -> 401
    assert c.get("/v1/meu-semideus").status_code == 401
    # Com token da app -> acessa SOMENTE seu próprio Semideus
    r_me = c.get("/v1/meu-semideus", headers=app_hdr)
    assert r_me.status_code == 200
    assert r_me.json()["semideus"]["nome"] == "Orfeu"

    r_html = c.get("/v1/meu-semideus/html", headers=app_hdr)
    assert r_html.status_code == 200
    assert "Orfeu" in r_html.text

    r_chat = c.post("/v1/meu-semideus/chat", headers=app_hdr, json={"mensagem": "oi Orfeu"})
    assert r_chat.status_code == 200
    assert r_chat.json()["semideus"] == "Orfeu"

    # Endpoint próprio do Gateway (Quíron)
    assert c.get("/semideus").status_code == 200
    assert "Quíron" in c.get("/semideus").text
    assert c.get("/api/semideus").json()["semideus"]["nome"] == "Quíron"


def test_perseu_detecta_erros_reais_aplica_autocura_e_delega_para_n2(tmp_path):
    from gateway import atlas
    repo = tmp_path / "investigador"
    repo.mkdir()
    (repo / "app").mkdir()
    (repo / "app" / "analyzer.py").write_text("# analyzer\n", encoding="utf-8")
    (repo / "app" / "gateway_client.py").write_text("# client\n", encoding="utf-8")
    manifest = {
        "name": "investigador",
        "description": "Investigador",
        "owner": "felipe",
        "jira_epic": "KAN-24",
        "database": {"name": "investigador_db"},
        "processes": [{"label": "com.flose.investigador", "port": 8020}],
        "sdlc": {"pasta": str(repo), "testes": "pytest -q"},
    }
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES('investigador', ?, 'active', 0, 0)",
        (json.dumps(manifest),),
    )
    db.garantir_modelo("qwen2.5vl:7b")
    now = time.time()
    for i in range(3):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, duration_s, error) "
            "VALUES(?, 'investigador', 'investigador', 'ver frames', 'qwen2.5vl:7b', 'generate', 4, 'failed', ?, 360.1, 'timed out')",
            (f"ai_inv_{i}", now - 600 - i * 60),
        )

    def db_fake(db_name, agora):
        assert db_name == "investigador_db"
        return {
            "banco": db_name,
            "jobs_por_status": {"concluido": 234, "erro": 32, "recebido": 16, "vendo_frames": 1},
            "jobs_travados": [{"job_id": "6f7b5363df62", "status": "vendo_frames", "idade_min": 35.0}],
            "jobs_transitorios": ["abf1040b85ea", "c62f1bdeaf9e"],
            "erros_recentes": [
                {"ts": now - 100, "job_id": "354dff09e19c", "etapa": "erro", "detalhe": '{"erro": "ver_frames", "detalhe": "GatewayError: timed out"}'},
                {"ts": now - 200, "job_id": "eeff29280864", "etapa": "erro", "detalhe": '{"erro": "ver_frames", "detalhe": "GatewayError: timed out"}'},
            ],
        }

    saude = semideuses.inspecionar_saude_app("investigador", db_reader=db_fake, agora=now)
    assert saude["status"] == "critico"
    tipos = {a["tipo"] for a in saude["achados"]}
    assert {"timeout_llm_recorrente", "conexao_gateway_transitoria", "fila_app_acumulada"} <= tipos

    cerbero_chamado = []
    reprocessados = []
    res = semideuses.diagnosticar_e_tratar(
        "investigador",
        saude_override=saude,
        chamar_cerbero=lambda: (cerbero_chamado.append(1) or {"ok": True, "acoes": [{"tipo": "destravar_fila"}]}),
        reprocessar_fn=lambda app, m, jid: (reprocessados.append(jid) or True, "HTTP 200"),
        pedir=lambda *a, **kw: {
            "ok": True, "model": "qwen2.5-coder:14b", "task_id": "t_diag",
            "response": json.dumps({
                "causa_raiz": "num_ctx 16384 estoura RAM no qwen2.5vl:7b",
                "precisa_n2": True,
                "acao_n2": "reduzir num_ctx para 4096 e fazer fallback em timed out",
            }),
        },
        usar_llm=True,
        publicar_no_chat=True,
    )
    assert res["ok"] is True
    # Na 1ª tentativa: transitórios e fila foram resolvidos em autocura N1; só timeout_llm_recorrente (precisa_n2=True) escalou!
    assert res["status"] == "delegado"
    assert len(cerbero_chamado) == 1
    assert reprocessados == ["abf1040b85ea", "c62f1bdeaf9e"]
    assert len(res["delegacoes"]) == 1
    assert len(res["tentativas_n1"]) >= 2

    dels = atlas.listar_delegacoes(origem="semideus")
    assert any(d["app"] == "investigador" and "timeout_llm_recorrente" in d["alvo"] and "já tentou antes de delegar" in d["acao_pedida"] for d in dels)
    assert res["rascunho"] is not None and res["rascunho"]["nota_odisseu"] >= 80

    hist = semideuses.historico_chat("investigador")
    assert len(hist) == 1 and "O que tentei corrigir primeiro" in hist[0]["conteudo"]

    met = semideuses.metricas_controle("investigador")
    assert met["autocuras"] >= 2
    assert met["delegacoes_n2"] == 1
    prom = sdlc_metricas.exportar_prometheus()
    assert "semideuses_delegacoes_n2 " in prom
    assert "semideuses_autocuras " in prom


def test_semideus_tenta_corrigir_sozinho_sem_delegar_e_so_delega_se_falhar(tmp_path):
    from gateway import atlas
    repo = tmp_path / "investigador"
    repo.mkdir()
    (repo / "app").mkdir()
    (repo / "app" / "analyzer.py").write_text("num_ctx = 16384\n", encoding="utf-8")
    manifest = {
        "name": "investigador",
        "description": "Investigador",
        "owner": "felipe",
        "jira_epic": "KAN-24",
        "processes": [{"label": "com.flose.investigador", "port": 8020}],
        "sdlc": {"pasta": str(repo), "testes": "pytest -q"},
    }
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES('investigador', ?, 'active', 0, 0)",
        (json.dumps(manifest),),
    )

    # Caso 1: Erro transitório resolvido por autocura -> NÃO delega ao N2!
    saude_trans = {
        "app": "investigador", "status": "atencao", "erros_ativos": 1, "resumo_texto": "conexão recusada",
        "achados": [{
            "tipo": "conexao_gateway_transitoria", "severidade": "media", "autocura_possivel": True, "exige_n2": False,
            "titulo": "2 jobs caíram por conexão recusada", "detalhe": "Gateway reiniciou",
            "jobs_transitorios": ["job1", "job2"],
        }],
    }
    r1 = semideuses.diagnosticar_e_tratar(
        "investigador", saude_override=saude_trans,
        reprocessar_fn=lambda app, m, jid: (True, "HTTP 200"),
        usar_llm=False, publicar_no_chat=False,
    )
    assert r1["status"] == "autocura"
    assert r1["delegacoes"] == []

    # Caso 2: Mesmo erro reincide na 2ª rodada -> agora SIM delega ao N2!
    r2 = semideuses.diagnosticar_e_tratar(
        "investigador", saude_override=saude_trans,
        reprocessar_fn=lambda app, m, jid: (True, "HTTP 200"),
        usar_llm=False, publicar_no_chat=False,
    )
    assert r2["status"] == "delegado"
    assert len(r2["delegacoes"]) == 1

    # Caso 3: Timeout de código resolvido via card SDD na esteira local (LLM + Odisseu >=80) -> NÃO delega ao N2!
    class JiraFake:
        def criar(self, epico, tit, desc, labels):
            return "KAN-777"

    card_ok = (
        "Pedido: Baixar num_ctx no analyzer\nSpec: card\nNível: 1\nArquivos: app/analyzer.py\nAceite: pytest -q\n\n"
        "O QUE:\nReduzir num_ctx de 16384 para 4096.\n\nPASSOS:\n1. Ajustar app/analyzer.py\n\nNÃO FAÇA:\n- Não mexer fora"
    )
    saude_to = {
        "app": "investigador", "status": "critico", "erros_ativos": 1, "resumo_texto": "4 timeouts",
        "achados": [{
            "tipo": "timeout_llm_recorrente", "severidade": "alta", "autocura_possivel": True, "exige_n2": True,
            "titulo": "4 timeouts em qwen2.5vl:7b", "detalhe": "num_ctx alto", "arquivos_sugeridos": "app/analyzer.py",
        }],
    }
    r3 = semideuses.diagnosticar_e_tratar(
        "investigador", saude_override=saude_to,
        chamar_cerbero=lambda: {"ok": True, "acoes": []},
        pedir=lambda *a, **kw: {
            "ok": True, "model": "qwen2.5-coder:14b", "task_id": "t3",
            "response": json.dumps({
                "causa_raiz": "num_ctx 16384 causa swap",
                "precisa_n2": False,
                "card": {"titulo": "Reduzir num_ctx no analyzer", "descricao": card_ok},
            }),
        },
        jira=JiraFake(),
        usar_llm=True, auto_criar_card=True, publicar_no_chat=False,
    )
    assert r3["status"] == "tratado_esteira"
    assert r3["delegacoes"] == []
    assert len(r3["cards_criados"]) == 1 and r3["cards_criados"][0]["card_key"] == "KAN-777"
    assert len(atlas.listar_delegacoes(origem="semideus")) == 1  # só a reincidência do Caso 2!


def test_semideus_chat_multimensagem_dedup_e_trabalho_autonomo(tmp_path):
    repo = tmp_path / "inv_chat"
    repo.mkdir()
    manifest = {"name": "investigador", "description": "Inv", "owner": "felipe", "jira_epic": "KAN-24", "sdlc": {"pasta": str(repo), "testes": "pytest -q"}}
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES('investigador', ?, 'active', 0, 0)",
        (json.dumps(manifest),),
    )

    # 1. Deduplicação: 3 relatórios automáticos idênticos seguidos colapsam em 1 só no historico_chat()
    for i in range(3):
        db.execute(
            "INSERT INTO semideuses_chat(app, semideus, papel, conteudo, criado_em) VALUES('investigador', 'Perseu', 'assistant', '🩺 Relatório repetido', ?)",
            (time.time() + i,),
        )
    h0 = semideuses.historico_chat("investigador")
    assert len(h0) == 1 and h0[0].get("repeticoes") == 3

    # 2. Chat multi-mensagem: 2 envios seguidos funcionam sem travar (atalho de erros + conversa LLM)
    r1 = semideuses.conversar("investigador", "Quais erros estão acontecendo agora?")
    assert r1["ok"] is True and "Relatório ao vivo" in r1["resposta"]

    r2 = semideuses.conversar(
        "investigador",
        "Quero um botão de exportar relatório",
        pedir=lambda *a, **kw: {"ok": True, "model": "qwen2.5-coder:7b", "task_id": "t2", "response": '{"resposta":"Boa ideia! Em qual formato?","pronto_para_card":false}'},
    )
    assert r2["ok"] is True and "Boa ideia" in r2["resposta"]
    assert len([m for m in semideuses.historico_chat("investigador") if m["papel"] == "user"]) == 2

    # 3. detalhe_semideus traz acoes + vigilancia e HTML da página tem blocos autônomos e finally no envio
    det = semideuses.detalhe_semideus("investigador")
    assert "acoes" in det and "vigilancia" in det and "delegacoes" in det
    pag = semideuses.renderizar_pagina_semideus("investigador")
    assert "Trabalho Autônomo" in pag
    assert "Delegações ao Conselho N2" in pag
    assert "finally{" in pag

    # 4. Panteão retorna feed_autonomo unificado
    from gateway import panteao
    pan = panteao.estado_completo_panteao()
    assert "feed_autonomo" in pan


def test_delegar_ajustes_esteira_simula_cria_e_deduplica(monkeypatch, tmp_path):
    from gateway import maturidade_semideuses
    repo = tmp_path / "inv_est"
    (repo / "app").mkdir(parents=True)
    (repo / "app" / "main.py").write_text("print('ok')\n", encoding="utf-8")
    (repo / "app" / "analyzer.py").write_text("num_ctx = 8192\n", encoding="utf-8")
    manifest = {
        "name": "investigador",
        "description": "Inv",
        "owner": "felipe",
        "jira_epic": "KAN-24",
        "sdlc": {"pasta": str(repo), "testes": "pytest -q"},
    }
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES('investigador', ?, 'active', 0, 0)",
        (json.dumps(manifest),),
    )

    mat_fake = {
        "app": "investigador",
        "metricas": [
            {
                "codigo": "INV-028", "dimensao": "I03", "status": "bad",
                "nome": "Contexto seguro nas chamadas (`app/analyzer.py`)",
                "valor": "alto", "meta": "ok",
                "o_que_e": "Limita num_ctx", "como_subir": "Ajustar `app/analyzer.py` para <= 8192.",
            },
            {
                "codigo": "INV-048", "dimensao": "I05", "status": "warn",
                "nome": "Tempo médio de execução", "valor": "150s", "meta": "<= 120s",
                "o_que_e": "Tempo na sandbox", "como_subir": "Reduzir timeout em `app/main.py`.",
            },
            {
                "codigo": "INV-001", "dimensao": "I01", "status": "ok",
                "nome": "Volume ok", "valor": "100", "meta": ">= 50",
                "o_que_e": "Jobs", "como_subir": "-",
            },
        ],
    }
    monkeypatch.setattr(maturidade_semideuses, "obter_maturidade_completa", lambda app, forcar=False: mat_fake)

    chamadas_jira = []

    class JiraFake:
        def criar(self, epico, tit, desc, labels):
            chamadas_jira.append((epico, tit, labels))
            return f"KAN-{100 + len(chamadas_jira)}"

    # 1. Simulação não chama Jira e gera prévias com nota >= 80
    sim = semideuses.delegar_ajustes_esteira("investigador", simular=True, jira=JiraFake())
    assert sim["ok"] is True and len(sim["previas"]) == 2
    assert all(p["nota_odisseu"] >= 80 for p in sim["previas"])
    assert chamadas_jira == []

    # 2. Envio real cria 2 cards no Jira
    res = semideuses.delegar_ajustes_esteira("investigador", simular=False, jira=JiraFake())
    assert len(res["criados"]) == 2
    assert [c["card_key"] for c in res["criados"]] == ["KAN-101", "KAN-102"]
    assert all(lbl == ["investigador", "sdlc", "pronto-para-ia"] for _, _, lbl in chamadas_jira)

    # 3. Segunda chamada deduplica os 2 cards já abertos
    res2 = semideuses.delegar_ajustes_esteira("investigador", simular=False, jira=JiraFake())
    assert res2["criados"] == [] and len(res2["existentes"]) == 2
    assert len(chamadas_jira) == 2

    # 4. Ajuste livre cria card auditado
    livre = semideuses.delegar_ajustes_esteira(
        "investigador",
        ajuste_livre={"titulo": "Melhorar sandbox", "pedido": "Adicionar rota de saúde em app/main.py", "arquivos": "app/main.py"},
        jira=JiraFake(),
    )
    assert len(livre["criados"]) == 1 and livre["criados"][0]["nota_odisseu"] >= 80


def test_inspecionar_saude_app_ignora_aviso_drive_nao_fatal(tmp_path):
    """aviso_drive (drive_travado / EDEADLK) não deve disparar erro_ambiente_ou_dep no Perseu."""
    _registrar_app_sdlc(tmp_path, "investigador", "KAN-24")
    saude = semideuses.inspecionar_saude_app(
        "investigador",
        db_reader=lambda db_name, now: {
            "jobs_por_status": {"concluido": 10},
            "jobs_travados": [],
            "jobs_transitorios": [],
            "erros_recentes": [
                {"ts": time.time(), "job_id": "abc", "etapa": "aviso_drive",
                 "detalhe": "OSError: [Errno 11] Resource deadlock avoided: '/x/videos_guardados/abc.mp4'"}
            ],
        },
    )
    assert not any(a["tipo"] == "erro_ambiente_ou_dep" for a in saude["achados"])


def test_ler_banco_app_ro_nao_marca_aguardando_nova_tentativa_como_travado(monkeypatch):
    """Jobs em retry agendado (`aguardando_nova_tentativa`) ou `com_n2` já soltaram o worker e não travam a fila."""
    queries: list[str] = []

    class _Cur:
        def execute(self, sql, params=None):
            queries.append(sql)

        def fetchall(self):
            sql = queries[-1]
            if "information_schema.tables" in sql:
                return [("jobs",)]
            if "GROUP BY status" in sql:
                return [("aguardando_nova_tentativa", 4), ("concluido", 10)]
            return []

    class _Conn:
        def set_session(self, **kw):
            pass

        def cursor(self):
            return _Cur()

        def close(self):
            pass

    monkeypatch.setattr(db, "usando_postgres", lambda: True)
    import sys, types
    fake_pg = types.SimpleNamespace(connect=lambda **kw: _Conn())
    monkeypatch.setitem(sys.modules, "psycopg2", fake_pg)

    out = semideuses._ler_banco_app_ro("investigador_db", time.time())
    sql_trav = next(q for q in queries if "WHERE status NOT IN" in q)
    assert "'aguardando_nova_tentativa'" in sql_trav
    assert "'com_n2'" in sql_trav
    assert out["jobs_travados"] == []
