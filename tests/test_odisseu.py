"""Testes do agente Odisseu (auditoria SDD, reescrita via fila de IA, portão pós-LLM, delegação N2, métricas e HTML)."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from gateway import atlas, db, main, odisseu, sdlc_metricas


class JiraFake:
    def __init__(self, issues=None):
        self.issues = list(issues or [])
        self.atualizacoes = []
        self.comentarios = []

    def buscar(self, jql):
        return self.issues

    def atualizar_card(self, key, descricao, add_labels=()):
        self.atualizacoes.append((key, descricao, list(add_labels)))

    def comentar(self, key, texto):
        self.comentarios.append((key, texto))


def _registrar_app_demo(tmp_path: Path, nome="falador", epico="KAN-122") -> Path:
    repo = tmp_path / nome
    repo.mkdir(exist_ok=True)
    (repo / "core").mkdir(exist_ok=True)
    (repo / "core" / "calc.py").write_text("def soma(a, b): return a + b\n")
    (repo / "tests").mkdir(exist_ok=True)
    manifest = {
        "description": "app teste",
        "owner": "felipe",
        "jira_epic": epico,
        "sdlc": {"pasta": str(repo), "testes": "pytest -q"},
    }
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 0, 0)",
        (nome, json.dumps(manifest)),
    )
    return repo


def test_auditar_card_pronto_vs_incompleto_e_comando_perigoso(tmp_path):
    _registrar_app_demo(tmp_path)

    card_ok = {
        "key": "KAN-10",
        "fields": {
            "summary": "Ajustar soma",
            "labels": ["sdlc", "pronto-para-ia", "falador"],
            "description": (
                "Pedido: ajustar soma\n"
                "Spec: card\n"
                "Nível: pleno\n"
                "Arquivos: core/calc.py, tests/test_calc.py (novo)\n"
                "Aceite: pytest -q tests/test_calc.py\n\n"
                "O QUE: somar dois números\n"
                "ASSINATURA: soma(a: int, b: int) -> int\n"
                "EXEMPLOS: soma(1, 2) == 3\n"
                "CASOS-LIMITE: zero e negativos\n"
                "PASSOS: validar entrada e retornar a + b\n"
                "NÃO FAÇA: não alterar outros arquivos\n"
            ),
        },
    }
    a_ok = odisseu.auditar_card(card_ok)
    assert a_ok["pronto"] is True and a_ok["nota"] == 100 and a_ok["problemas"] == []

    # Descobre app pelo épico pai, mas bloqueia comando perigoso e arquivo inexistente
    card_ruim = {
        "key": "KAN-11",
        "fields": {
            "summary": "Fazer algo",
            "labels": ["pronto-para-ia"],
            "parent": {"key": "KAN-122"},
            "description": "Spec: card\nArquivos: nao_existe.py\nAceite: rm -rf /tmp/x\n",
        },
    }
    a_ruim = odisseu.auditar_card(card_ruim)
    assert a_ruim["pronto"] is False
    assert a_ruim["app"] == "falador"
    assert any("proibida/perigosa" in p for p in a_ruim["problemas"])
    assert any("não existe" in p for p in a_ruim["problemas"])

    # Bloqueia comando Aceite: com aspas abertas (evita 6 voltas de unexpected EOF)
    card_aspas = {
        "key": "KAN-12",
        "fields": {
            "summary": "Aspas quebradas",
            "labels": ["pronto-para-ia", "falador"],
            "parent": {"key": "KAN-122"},
            "description": 'Spec: card\nArquivos: calc.py\nAceite: python3 -c "print(1)\nO QUE: testar\nPASSOS: rodar\nNÃO FAÇA: quebrar\n',
        },
    }
    a_asp = odisseu.auditar_card(card_aspas)
    assert a_asp["pronto"] is False
    assert any("sintaxe inválida" in p for p in a_asp["problemas"])


def test_odisseu_ajusta_card_com_llm_e_delega_quando_ambiguo_ou_alucinado(tmp_path):
    _registrar_app_demo(tmp_path)

    issue_ajustavel = {
        "key": "KAN-20",
        "fields": {
            "summary": "Adicionar teste em calc.py",
            "labels": ["pronto-para-ia"],
            "parent": {"key": "KAN-122"},
            "description": "Precisamos testar melhor a função soma.",
        },
    }
    issue_ambiguo = {
        "key": "KAN-21",
        "fields": {
            "summary": "Melhorar tudo",
            "labels": ["pronto-para-ia", "falador"],
            "description": "Deixar o app melhor.",
        },
    }
    issue_alucinado = {
        "key": "KAN-22",
        "fields": {
            "summary": "Mexer em algo",
            "labels": ["pronto-para-ia", "falador"],
            "description": "Corrigir módulo fantasma.",
        },
    }

    def pedir_fake(prompt, titulo, modelo=None):
        if "KAN-20" in titulo:
            return {
                "ok": True, "model": "qwen2.5-coder:14b", "task_id": "ai_od_1", "priority": 2,
                "response": json.dumps({
                    "conseguiu": True,
                    "resumo": "Preenchidos Arquivos, Aceite e seções SDD.",
                    "descricao_nova": (
                        "Pedido: testar função soma\n"
                        "Spec: card\n"
                        "Nível: pleno\n"
                        "Arquivos: core/calc.py, tests/test_calc.py (novo)\n"
                        "Aceite: pytest -q tests/test_calc.py\n\n"
                        "O QUE: garantir teste unitário de soma\n"
                        "ASSINATURA: soma(a, b)\n"
                        "EXEMPLOS: soma(2, 3) == 5\n"
                        "CASOS-LIMITE: 0 e negativos\n"
                        "PASSOS: criar tests/test_calc.py\n"
                        "NÃO FAÇA: não alterar arquivos fora do escopo\n"
                    ),
                }),
            }
        if "KAN-21" in titulo:
            return {
                "ok": True, "model": "qwen2.5-coder:14b", "task_id": "ai_od_2", "priority": 2,
                "response": json.dumps({"conseguiu": False, "motivo_delegacao": "Pedido vago demais sem escopo técnico."}),
            }
        # KAN-22: LLM diz conseguiu=True mas alucina arquivo inexistente sem (novo) -> portão pós-LLM barra e delega!
        return {
            "ok": True, "model": "qwen2.5-coder:14b", "task_id": "ai_od_3", "priority": 2,
            "response": json.dumps({
                "conseguiu": True,
                "resumo": "tentativa",
                "descricao_nova": "Spec: card\nArquivos: arquivo_fantasma.py\nAceite: pytest -q\nO QUE: x\nPASSOS: y\nNÃO FAÇA: z\n",
            }),
        }

    jira = JiraFake([issue_ajustavel, issue_ambiguo, issue_alucinado])
    r = odisseu.rodar_ciclo(max_cards=5, jira=jira, pedir=pedir_fake)
    assert r["ok"] is True

    por_key = {x["key"]: x for x in r["resultados"]}
    assert por_key["KAN-20"]["status"] == "ajustado"
    assert por_key["KAN-21"]["status"] == "delegado"
    assert por_key["KAN-22"]["status"] == "delegado"  # portão pós-LLM barrou a alucinação!

    # Só KAN-20 foi atualizado no Jira (com label 'falador' adicionada)
    assert len(jira.atualizacoes) == 1
    assert jira.atualizacoes[0][0] == "KAN-20" and "falador" in jira.atualizacoes[0][2]

    # N2 conclui 1 das 2 delegações -> valida todas as métricas + Prometheus
    d_kan21 = por_key["KAN-21"]["delegacao_id"]
    atlas.atualizar_delegacao(d_kan21, status="concluida", resolucao="Card refinado no Jira pelo N2.")

    mo = odisseu.metricas_controle()
    assert mo["cards_inspecionados"] == 3
    assert mo["precisaram_ajuste"] == 3
    assert mo["ajustados_sozinho"] == 1
    assert mo["delegados"] == 2
    assert mo["solucao_odisseu_pct"] == 33.3
    assert mo["delegacao_n2_pct"] == 66.7
    assert mo["solucao_n2_pct"] == 50.0

    prom = sdlc_metricas.exportar_prometheus()
    assert "odisseu_solucao_odisseu_pct 33.3" in prom
    assert "odisseu_delegacao_n2_pct 66.7" in prom
    assert "odisseu_solucao_n2_pct 50.0" in prom


def test_rotas_api_odisseu_e_panel_html():
    cl = TestClient(main.app)
    r = cl.get("/v1/odisseu")
    assert r.status_code == 200
    body = r.json()
    assert "metricas" in body and "ao_vivo" in body and "passos" in body

    assert cl.get("/v1/admin/odisseu").status_code == 401
    hdr = {"Authorization": "Bearer admin-test"}
    assert cl.get("/v1/admin/odisseu", headers=hdr).status_code == 200
    assert cl.post("/v1/admin/odisseu/pausar", headers=hdr).json()["pausado"] is True
    assert cl.post("/v1/admin/odisseu/retomar", headers=hdr).json()["pausado"] is False

    html = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()
    for trecho in (
        '["odisseu","🧭 Odisseu"]',
        "async odisseu(v){",
        "/v1/admin/odisseu",
        "odisseu-live",
        "Solução do Odisseu",
        "Delegações do Odisseu → Agente N2",
    ):
        assert trecho in html


def test_odisseu_usa_playbook_e_arma_do_prometeu(tmp_path, monkeypatch):
    from gateway import ai_queue, playbooks, prometeu

    # 1. Playbook do Odisseu existe e cabe inteiro na janela de injeção sem truncar
    pb = playbooks.ler_playbook("odisseu")
    assert "Manual de Combate" in pb["conteudo"]
    assert "(novo)" in pb["conteudo"]
    assert len(pb["conteudo"]) <= playbooks.MAX_CHARS_INJECAO

    # 2. _arma_odisseu obedece o Prometeu (modelo, temperature e num_ctx)
    monkeypatch.setattr(
        prometeu,
        "arma_para_agente",
        lambda ag, **kw: {"modelo": "phi4:14b", "num_ctx": 6144, "temperature": 0.15},
    )
    m, opts = odisseu._arma_odisseu()
    assert m == "phi4:14b" and opts["num_ctx"] == 6144 and opts["temperature"] == 0.15

    # 3. pedir_llm injeta o playbook no prompt enviado à Fila de IA com a arma do Prometeu
    capturado = {}

    class _Fut:
        def result(self, timeout=None):
            return {"response": '{"conseguiu": true}'}

    class _Task:
        task_id = "ai_odisseu_test"
        priority = odisseu.PRIORIDADE
        future = _Fut()

    class _Worker:
        def is_alive(self):
            return True

    class _FakeQueue:
        _worker = _Worker()

        def submit(self, app, *, kind, model, payload, category, title, priority, caller, acao):
            capturado.update(model=model, payload=payload, category=category, priority=priority, caller=caller)
            return _Task()

    monkeypatch.setattr(ai_queue, "get_queue", lambda: _FakeQueue())
    r = odisseu.pedir_llm("Refinar KAN-99", "refinar KAN-99")
    assert r["ok"] is True and r["model"] == "phi4:14b"
    assert capturado["model"] == "phi4:14b"
    assert capturado["payload"]["options"]["num_ctx"] == 6144
    assert "MANUAL OPERACIONAL DO AGENTE" in capturado["payload"]["prompt"]
    assert "Odisseu — Manual de Combate" in capturado["payload"]["prompt"]
    assert "project = KAN" in odisseu.JQL_ENTRADA and "ORDER BY created ASC" in odisseu.JQL_ENTRADA
    assert odisseu.MAX_POR_RODADA >= 10

    # 4. Odisseu usa buscar_todos (paginação completa) quando disponível para ver TODOS os cards desde KAN-1
    class JiraPaginado(JiraFake):
        def __init__(self):
            super().__init__([])
            self.usou_todos = False

        def buscar_todos(self, jql):
            self.usou_todos = True
            return [{"key": f"KAN-{i}", "fields": {"summary": f"Card {i}", "labels": [], "description": ""}} for i in range(1, 61)]

    jp = JiraPaginado()
    rc = odisseu.rodar_ciclo(max_cards=2, jira=jp)
    assert jp.usou_todos is True and rc["ok"] is True
    assert rc["estado"]["total_jira"] == 60 and rc["estado"]["pendentes_jira"] == 60
