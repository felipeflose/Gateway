"""Testes completos da 🌈 Íris: regra `iris/prioridade-total`, Odisseu, Zeus, Esteira, 100 métricas e aba do painel."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from gateway import (
    config,
    db,
    iris,
    iris_metricas,
    main,
    maturidade_agentes,
    maturidade_semideuses,
    odisseu,
    olimpo,
    playbooks,
    prometeu,
    registry,
    sdlc,
    sdlc_agente,
    sdlc_metricas,
    socrates,
    tartaro_metricas,
    tempo_real,
    zeus,
)


def _registrar_app(tmp_path: Path, name: str, epic: str = "KAN-100"):
    import json
    import time
    pasta = tmp_path / name
    (pasta / "tests").mkdir(parents=True, exist_ok=True)
    (pasta / "app.py").write_text("def ok():\n    return True\n", encoding="utf-8")
    (pasta / "tests" / f"test_{name}.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    m = {
        "name": name,
        "description": f"app {name}",
        "owner": "felipe",
        "jira_epic": epic,
        "processes": [{"match": f"python -m {name}_fake_process"}],
        "ai": {"providers": ["ollama"], "models": ["qwen2.5:7b"], "priority": 3},
        "whatsapp": {"group": "120363000000000001@g.us", "webhook": "http://127.0.0.1:9/hook", "file_roots": [str(pasta)]},
        "catalog": {"pipelines": [{"name": "fluxo", "description": "x"}]},
        "sdlc": {"pasta": str(pasta), "testes": ".venv/bin/python -m pytest -q"},
    }
    if name in ("gateway", "admin"):
        agora = time.time()
        db.execute(
            "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'sistema', ?, ?)",
            (name, json.dumps(m, ensure_ascii=False), agora, agora),
        )
    else:
        registry.register(m)
    return pasta


def _desc_pronta(app: str, test_rel: str) -> str:
    return (
        f"Pedido: Ajuste prioritário em {app}\n"
        f"Spec: card\n"
        f"Nível: 2\n"
        f"Arquivos: app.py, {test_rel}\n"
        f"Aceite: .venv/bin/python -m pytest -q {test_rel}\n\n"
        "O QUE: Garantir comportamento esperado.\n"
        "PASSOS: Validar alteração.\n"
        "CASOS-LIMITE: Sem regressão.\n"
        "NÃO FAÇA: Não expor segredo.\n"
    )


def _issue(key: str, *, summary: str, labels: list[str], created: str, parent: str | None = "KAN-2397",
           priority: str = "High", issuetype: str = "Tarefa", status: str = "Tarefas pendentes",
           description: str = "", comments: list[str] | None = None) -> dict:
    return {
        "key": key,
        "fields": {
            "summary": summary,
            "labels": list(labels),
            "created": created,
            "parent": {"key": parent} if parent else None,
            "priority": {"name": priority},
            "issuetype": {"name": issuetype},
            "status": {"name": status},
            "description": description,
            "comment": {"comments": [{"body": c} for c in (comments or [])]},
        },
    }


class _JiraIrisFake:
    def __init__(self, issues: list[dict]):
        self.issues = issues
        self.comentarios: dict[str, list[str]] = {}
        self.movimentos: list[tuple[str, str]] = []
        self.atualizacoes: list[tuple[str, str, list[str] | None]] = []

    def buscar(self, jql: str, limit: int = 50):
        return self.buscar_todos(jql)

    def buscar_todos(self, jql: str):
        if jql == iris.JQL_IRIS_EPICOS or "issuetype = Epic" in jql:
            return [it for it in self.issues if iris.eh_epico_iris(it)]
        if jql == iris.JQL_IRIS or jql == odisseu.JQL_IRIS:
            return [it for it in self.issues if iris.eh_card_iris(it) and not iris.eh_epico_iris(it)]
        return [it for it in self.issues if not iris.eh_epico_iris(it)]

    def comentar(self, key: str, texto: str):
        self.comentarios.setdefault(key, []).append(texto)

    def mover(self, key: str, status: str):
        self.movimentos.append((key, status))

    def atualizar_card(self, key: str, desc_nova: str, add_labels: list[str] | None = None):
        self.atualizacoes.append((key, desc_nova, add_labels))


def test_zeus_confirma_e_so_rebaixa_em_conflito_ou_slo():
    card = _issue(
        "KAN-2373",
        summary="[Íris] Estancar vazamento de tokens",
        labels=["iris/prioridade-total", "sdlc/falador/pronto-para-ia"],
        created="2026-12-20T07:16:16.000-0300",
    )
    ok_res = zeus.confirmar_prioridade_iris(
        card,
        app="falador",
        seguranca={"segredos_ativos": 0, "portas_publicas": 0, "criticas_altas": 0},
        mem={"nivel": 1, "livre_gb": 5.0, "swap_gb": 1.0},
        slos=[],
        disco_saude={"ssd_livre_gb": 80.0},
    )
    assert ok_res["aprovada"] is True
    assert ok_res["rebaixada"] is False
    assert ok_res["prioridade_fila"] == 0

    # Conflito de segurança na Égide -> Zeus rebaixa e gera comentário justificado
    reb_seg = zeus.confirmar_prioridade_iris(
        card,
        app="falador",
        seguranca={"segredos_ativos": 1, "portas_publicas": 0, "criticas_altas": 0},
        mem={"nivel": 1, "livre_gb": 5.0},
        slos=[],
        disco_saude={"ssd_livre_gb": 80.0},
    )
    assert reb_seg["rebaixada"] is True
    assert reb_seg["motivo_tipo"] == "conflito_seguranca"
    assert "[Zeus]" in reb_seg["comentario_zeus"]

    # SLO crítico estourado -> Zeus rebaixa e gera comentário justificado
    reb_slo = zeus.confirmar_prioridade_iris(
        card,
        app="falador",
        seguranca={"segredos_ativos": 0, "portas_publicas": 0, "criticas_altas": 0},
        mem={"nivel": 4, "livre_gb": 0.4},
        slos=[{"id": "x", "nome": "Fila", "ok": False, "severidade": "critica", "valor": 10, "unidade": "%"}],
        disco_saude={"ssd_livre_gb": 80.0},
    )
    assert reb_slo["rebaixada"] is True
    assert "SLO" in reb_slo["motivo"] or "RAM" in reb_slo["motivo"]
    assert "[Zeus]" in reb_slo["comentario_zeus"]


def test_regra_dupla_labels_e_ordenacao_kan2373_antes_de_kan2356(tmp_path):
    _registrar_app(tmp_path, "falador", "KAN-10")
    _registrar_app(tmp_path, "gateway", "KAN-1")

    assert sdlc.extrair_app_label("sdlc/falador/pronto-para-ia") == "falador"
    assert sdlc.extrair_app_label("sdlc/gateway/pronto-para-ia") == "gateway"
    assert odisseu.descobrir_app(["iris/prioridade-total", "sdlc/falador/pronto-para-ia"])[0] == "falador"

    c2356 = _issue(
        "KAN-2356",
        summary="[Íris] Corrigir docs 7 guardiões para 13+13",
        labels=["iris/prioridade-total", "sdlc/gateway/pronto-para-ia"],
        created="2026-12-19T17:21:56.000-0300",
        description=_desc_pronta("gateway", "tests/test_gateway.py"),
    )
    c2373 = _issue(
        "KAN-2373",
        summary="[Íris] Estancar vazamento de tokens Opus terça 04:00",
        labels=["iris/prioridade-total", "sdlc/falador/pronto-para-ia"],
        created="2026-12-20T07:16:16.000-0300",
        description=_desc_pronta("falador", "tests/test_falador.py"),
    )
    normal = _issue(
        "KAN-50",
        summary="Card comum antigo",
        labels=["falador", "sdlc", "pronto-para-ia"],
        created="2026-12-10T10:00:00.000-0300",
        parent="KAN-10",
        description=_desc_pronta("falador", "tests/test_falador.py"),
    )

    ord_iris = iris.ordenar_cards_iris([c2356, c2373])
    assert [c["key"] for c in ord_iris] == ["KAN-2373", "KAN-2356"]

    # Também na fila da Esteira SDLC: cards da Íris vêm na frente (KAN-2373 -> KAN-2356) acima do normal
    jira = _JiraIrisFake([normal, c2356, c2373])
    prontos = sdlc.cards_prontos(buscar=jira.buscar_todos)
    keys = [p["key"] for p in prontos]
    assert keys[:3] == ["KAN-2373", "KAN-2356", "KAN-50"]

    # Remoção de label de execução após entrega preserva `iris/prioridade-total`
    removidas = []
    fake_j = SimpleNamespace(tirar_label=lambda k, lb: removidas.append((k, lb)))
    sdlc_agente._tirar_label_execucao(fake_j, "KAN-2373", {"labels": ["iris/prioridade-total", "sdlc/falador/pronto-para-ia"]})
    assert removidas == [("KAN-2373", "sdlc/falador/pronto-para-ia")]


def test_odisseu_fura_fila_kan2373_e_kan2356_com_comentarios_e_move_status(tmp_path, monkeypatch):
    _registrar_app(tmp_path, "falador", "KAN-10")
    _registrar_app(tmp_path, "gateway", "KAN-1")
    monkeypatch.setattr(zeus, "confirmar_prioridade_iris", lambda issue, **kw: {
        "card_key": issue["key"], "app": kw.get("app"), "eh_iris": True,
        "aprovada": True, "rebaixada": False, "motivo_tipo": "aprovado",
        "motivo": "Prioridade máxima aprovada pelo Zeus", "prioridade_fila": 1,
        "comentario_zeus": "", "verificado_em": 1.0,
    })

    # Simula linhas antigas `delegado` que existiam antes da nova regra: Odisseu NÃO pode pular!
    for k, app in (("KAN-2373", "falador"), ("KAN-2356", "gateway")):
        db.execute(
            "INSERT INTO odisseu_cards(card_key, app, titulo, nota_antes, nota_depois, problemas, status, resumo_acao, criado_em, atualizado_em) "
            "VALUES(?, ?, 'antigo', 0, 0, 'sem app', 'delegado', 'antes da regra', 100, 100)",
            (k, app),
        )

    epico = _issue("KAN-2397", summary="[Íris] Melhorias básicas do ecossistema", labels=["iris/prioridade-total", "sdlc/iris/pronto-para-ia"],
                   created="2026-12-19T12:00:00.000-0300", parent=None, issuetype="Epic")
    c2356 = _issue("KAN-2356", summary="[Íris] Docs 13+13", labels=["iris/prioridade-total", "sdlc/gateway/pronto-para-ia"],
                   created="2026-12-19T17:21:56.000-0300", description=_desc_pronta("gateway", "tests/test_gateway.py"))
    c2373 = _issue("KAN-2373", summary="[Íris] Estancar tokens", labels=["iris/prioridade-total", "sdlc/falador/pronto-para-ia"],
                   created="2026-12-20T07:16:16.000-0300", description=_desc_pronta("falador", "tests/test_falador.py"))
    normais = [
        _issue(f"KAN-{i}", summary=f"Normal {i}", labels=["gateway", "sdlc", "pronto-para-ia"],
               created=f"2026-12-01T10:{i:02d}:00.000-0300", parent="KAN-1",
               description=_desc_pronta("gateway", "tests/test_gateway.py"))
        for i in range(1, 8)
    ]

    jira = _JiraIrisFake([epico, *normais, c2356, c2373])
    res = odisseu.rodar_ciclo(max_cards=4, jira=jira)
    assert res["ok"] is True
    assert res["iris_fila_ordem"] == ["KAN-2373", "KAN-2356"]
    assert [r["key"] for r in res["resultados"][:2]] == ["KAN-2373", "KAN-2356"]

    # Ambos receberam comentário de assumido com Plano em 1 linha + comentário de resultado + movimento de status!
    for key in ("KAN-2373", "KAN-2356"):
        coms = jira.comentarios[key]
        assert any("Assumi card da 🌈 Íris" in c and "Plano:" in c for c in coms), coms
        assert any("Resultado (🌈 Íris):" in c for c in coms), coms
        assert (key, "Em andamento") in jira.movimentos
        row = iris.obter_card(key)
        assert row is not None
        assert row["comentario_assumido"] == 1
        assert "\n" not in row["plano_uma_linha"]
        assert row["ciclos_sem_resposta"] == 0

    # Segundo ciclo sem `forcar` não duplica comentários de assumido
    res2 = odisseu.rodar_ciclo(max_cards=4, jira=jira)
    assert res2["ok"] is True
    assert len(jira.comentarios["KAN-2373"]) == 2


def test_odisseu_comenta_rebaixamento_zeus_e_usa_p1_na_llm(tmp_path, monkeypatch):
    _registrar_app(tmp_path, "falador", "KAN-10")
    card_vago = _issue(
        "KAN-2380",
        summary="[Íris] Ajustar fila",
        labels=["iris/prioridade-total", "sdlc/falador/pronto-para-ia"],
        created="2026-12-20T08:00:00.000-0300",
        description="Descrição curta.",
    )

    # 1) Quando Zeus rebaixa por segurança, Odisseu comenta justificativa e NÃO chama LLM
    monkeypatch.setattr(zeus, "confirmar_prioridade_iris", lambda issue, **kw: {
        "card_key": issue["key"], "app": kw.get("app"), "eh_iris": True,
        "aprovada": False, "rebaixada": True, "motivo_tipo": "conflito_seguranca",
        "motivo": "Segredo ativo detectado", "prioridade_fila": 4,
        "comentario_zeus": "⚡ [Zeus] Rebaixada por conflito crítico de segurança.", "verificado_em": 1.0,
    })
    jira = _JiraIrisFake([card_vago])
    chamou_llm = []
    res = odisseu.rodar_ciclo(jira=jira, pedir=lambda p, t, prioridade=None: chamou_llm.append(prioridade) or {"ok": False})
    assert res["resultados"][0]["status"] == "rebaixado_zeus"
    assert any("[Zeus]" in c for c in jira.comentarios["KAN-2380"])
    assert chamou_llm == []

    # 2) Quando Zeus aprova no próximo ciclo, Odisseu reavalia e chama LLM em P1!
    monkeypatch.setattr(zeus, "confirmar_prioridade_iris", lambda issue, **kw: {
        "card_key": issue["key"], "app": kw.get("app"), "eh_iris": True,
        "aprovada": True, "rebaixada": False, "motivo_tipo": "aprovado",
        "motivo": "OK", "prioridade_fila": 1, "comentario_zeus": "", "verificado_em": 2.0,
    })
    card_vago["fields"]["comment"]["comments"].append({"body": "⚡ [Zeus] Rebaixada"})
    odisseu.rodar_ciclo(jira=jira, pedir=lambda p, t, prioridade=None: chamou_llm.append(prioridade) or {"ok": False, "error": "teste"})
    assert chamou_llm == [1]


def test_cem_metricas_exclusivas_iris_sem_colisao(tmp_path):
    _registrar_app(tmp_path, "falador", "KAN-10")
    iris_metricas.limpar_cache()
    mat = iris_metricas.calcular_maturidade_iris(forcar=True)
    assert mat["agente"] == "iris"
    assert mat["total_metricas"] == 100
    assert len(mat["metricas"]) == 100
    assert len(mat["dimensoes"]) == 10
    assert all(d["total"] == 10 for d in mat["dimensoes"])

    codigos = [m["codigo"] for m in mat["metricas"]]
    ids = [m["id"] for m in mat["metricas"]]
    nomes = [m["nome"] for m in mat["metricas"]]
    assert codigos[0] == "IRI-001" and codigos[-1] == "IRI-100"
    assert len(set(codigos)) == 100
    assert len(set(ids)) == 100
    assert len(set(nomes)) == 100

    # Zero colisão com as 2.600 métricas existentes (1400 agentes + 500 semideuses + 700 tártaro)
    outros_codigos = set()
    outros_nomes = set()
    for ag_id in maturidade_agentes.ORDEM_AGENTES_GW:
        ag = maturidade_agentes.calcular_maturidade_agente(ag_id, persistir=False)
        for m in ag["metricas"]:
            outros_codigos.add(m["codigo"])
            outros_nomes.add(m["nome"])
    mat_tar = tartaro_metricas.calcular_metricas_tartaro(forcar=True, persistir=False)
    for m in mat_tar["metricas"]:
        outros_codigos.add(m["codigo"])
        outros_nomes.add(m["nome"])
    demo = maturidade_semideuses.calcular_maturidade_app("falador", persistir=False)
    for m in demo["metricas"]:
        outros_codigos.add(m["codigo"])
        outros_nomes.add(m["nome"])

    assert not (set(codigos) & outros_codigos)
    assert not (set(nomes) & outros_nomes)

    # Persiste em agente_maturidade e agente_maturidade_hist
    salvo = db.one("SELECT * FROM agente_maturidade WHERE agente='iris'")
    assert salvo is not None and salvo["total_metricas"] == 100
    assert len(iris_metricas.historico_iris(10)) >= 1
    filt = iris_metricas.calcular_maturidade_iris(dimensao="IR02")
    assert len(filt["metricas"]) == 10


def test_rotas_painel_ecosistema_e_prometeu(tmp_path, monkeypatch):
    _registrar_app(tmp_path, "gateway", "KAN-1")
    monkeypatch.setattr(sdlc_agente, "_jira", lambda: _JiraIrisFake([]))
    client = TestClient(main.app)
    hdr = {"Authorization": f"Bearer {config.ADMIN_TOKEN}"}

    r_redir = client.get("/iris", follow_redirects=False)
    assert r_redir.status_code == 307 and r_redir.headers["location"] == "/#iris"

    assert client.get("/v1/admin/iris").status_code == 401
    r_pub = client.get("/v1/iris")
    assert r_pub.status_code == 200
    assert r_pub.json()["meta"]["id"] == "iris"

    r_adm = client.get("/v1/admin/iris", headers=hdr)
    assert r_adm.status_code == 200
    assert len(r_adm.json()["slos"]) == 4

    r_mat = client.get("/v1/iris/maturidade")
    assert r_mat.status_code == 200 and r_mat.json()["total_metricas"] == 100

    r_rec = client.post("/v1/admin/iris/maturidade/recalcular", headers=hdr)
    assert r_rec.status_code == 200 and r_rec.json()["total_metricas"] == 100

    r_p = client.post("/v1/admin/iris/pausar", headers=hdr, json={"motivo": "teste"})
    assert r_p.status_code == 200 and r_p.json()["pausado"] is True
    assert client.post("/v1/admin/iris/retomar", headers=hdr).json()["pausado"] is False

    r_rodar = client.post("/v1/admin/iris/rodar", headers=hdr, json={"acionar_odisseu": False})
    assert r_rodar.status_code == 200 and r_rodar.json()["ok"] is True
    assert client.post("/v1/admin/iris/cards/KAN-2373/reavaliar", headers=hdr).json()["ok"] is True

    monkeypatch.setattr("gateway.panteao.pedir_llm", lambda *a, **kw: {
        "ok": True, "response": '{"diagnostico":"Fila saudável","acoes_imediatas":["Monitorar KAN-2373"],"delegar_n2":false}',
        "model": "qwen2.5:7b", "task_id": "t_diag",
    })
    r_diag = client.post("/v1/admin/iris/diagnosticar", headers=hdr)
    assert r_diag.status_code == 200 and r_diag.json()["ok"] is True

    # Integrações do ecossistema
    assert "iris" in prometeu.PERFIS_ARMAS_AGENTE
    assert playbooks.ler_playbook("iris")["conteudo"]
    assert (Path("docs/IRIS.md")).is_file()
    assert (Path("gateway/static/iris_painel.js")).is_file()

    panel_html = Path("gateway/panel.html").read_text(encoding="utf-8")
    assert '["iris","🌈 Íris"]' in panel_html
    assert "VIEW_IRIS" in panel_html
    assert "/static/iris_painel.js" in panel_html

    kpis_soc = socrates.coletar_todos_kpis()["kpis"]
    assert any(k["kpi_id"] == "agente:iris:maturidade" for k in kpis_soc)
    assert any(k["alvo_agente"] == "iris" for k in kpis_soc)

    snap_tr = tempo_real.snapshot_tempo_real()
    assert any(a["id"] == "iris" for a in snap_tr["agentes_agora"])
    assert "iris_cobertura_sla" in tempo_real.EXPLICACOES_METRICAS

    ol = olimpo.executar_pedido("como está a fila da Íris?", usar_llm=False)
    assert ol["destino"] == "iris"

    prom = sdlc_metricas.exportar_prometheus()
    assert "iris_cobertura_sla_pct" in prom and "iris_maturidade_pct" in prom


def test_card_que_sai_da_fila_deixa_de_contar_e_volta(tmp_path):
    _registrar_app(tmp_path, "falador", "KAN-10")
    fica = _issue("KAN-900", summary="fica", labels=["iris/prioridade-total"], created="2026-12-01T00:00:00.000-0300")
    sai = _issue("KAN-901", summary="sai", labels=["iris/prioridade-total"], created="2026-12-02T00:00:00.000-0300")
    iris.rodar_ciclo(jira=_JiraIrisFake([fica, sai]), acionar_odisseu=False)
    assert iris.obter_card("KAN-901")["ordem_fila"] > 0 and iris.coletar_saude()["cards_ativos"] == 2

    sem_label = _issue("KAN-901", summary="sai", labels=["sdlc"], created="2026-12-02T00:00:00.000-0300")
    sem_label["fields"]["parent"] = None
    sem_label["fields"]["status"] = {"name": "Em andamento"}
    iris.rodar_ciclo(jira=_JiraIrisFake([fica, sem_label]), acionar_odisseu=False)
    fora = iris.obter_card("KAN-901")
    assert (fora["ordem_fila"], fora["odisseu_status"], fora["status_jira"]) == (0, "fora_da_fila", "Em andamento")
    assert iris.coletar_saude()["cards_ativos"] == 1 and iris.obter_card("KAN-900")["ordem_fila"] == 1

    iris.rodar_ciclo(jira=_JiraIrisFake([fica, sai]), acionar_odisseu=False)
    assert iris.obter_card("KAN-901")["odisseu_status"] == "pendente" and iris.coletar_saude()["cards_ativos"] == 2
