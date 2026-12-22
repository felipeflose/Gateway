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


def test_odisseu_preserva_links_instagram_e_urls_originais_ao_reescrever(tmp_path):
    """Mesmo que a LLM remova o link do Instagram ao reescrever o card (e inclusive em `inlineCard` ADF),
    o Odisseu instrui no prompt, preserva deterministicamente na descrição e grava como link ADF clicável."""
    from gateway import sdlc_agente

    _registrar_app_demo(tmp_path, nome="investigador", epico="KAN-200")
    url_ig_1 = "https://www.instagram.com/reel/Dg8dUYwPPe9/"
    url_ig_2 = "https://www.instagram.com/p/DgxYEU-AHUn/"

    # Caso A: ADF com mark link e inlineCard no card original + LLM esquece os dois links ao reescrever
    issue_ig = {
        "key": "KAN-9901",
        "fields": {
            "summary": "Integrar animações SVG no investigador",
            "labels": ["investigador"],
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [
                            {"type": "text", "text": "Origem: "},
                            {"type": "text", "text": url_ig_1, "marks": [{"type": "link", "attrs": {"href": url_ig_1}}]},
                            {"type": "text", "text": " (Igor Henrique)"},
                        ],
                    },
                    {
                        "type": "paragraph",
                        "content": [
                            {"type": "text", "text": "Outro post: "},
                            {"type": "inlineCard", "attrs": {"url": url_ig_2}},
                        ],
                    },
                ],
            },
        },
    }

    prompt_capturado = {}

    def pedir_que_esquece_link(prompt, titulo, modelo=None):
        prompt_capturado["prompt"] = prompt
        return {
            "ok": True,
            "model": "qwen2.5-coder:14b",
            "task_id": "ai_od_ig",
            "priority": 2,
            "response": json.dumps({
                "conseguiu": True,
                "resumo": "Padronizado no molde SDD.",
                "descricao_nova": (
                    "Pedido: ajustar cálculo com base no vídeo\n"
                    "Spec: card\n"
                    "Nível: 2\n"
                    "Arquivos: core/calc.py, tests/test_calc.py (novo)\n"
                    "Aceite: pytest -q tests/test_calc.py\n\n"
                    "O QUE: somar dois números\n"
                    "ASSINATURA: soma(a, b)\n"
                    "EXEMPLOS: soma(1, 2) == 3\n"
                    "CASOS-LIMITE: zero\n"
                    "PASSOS: ajustar calc\n"
                    "NÃO FAÇA: mexer fora do escopo\n"
                ),
            }),
        }

    jira = JiraFake([issue_ig])
    res = odisseu.processar_card(issue_ig, jira=jira, pedir=pedir_que_esquece_link)
    assert res["status"] == "ajustado"
    assert url_ig_1 in prompt_capturado["prompt"]
    assert url_ig_2 in prompt_capturado["prompt"]
    assert "NUNCA apague URLs/links originais" in prompt_capturado["prompt"]

    assert len(jira.atualizacoes) == 1
    desc_enviada = jira.atualizacoes[0][1]
    assert url_ig_1 in desc_enviada
    assert url_ig_2 in desc_enviada
    assert "(Igor Henrique)" in desc_enviada
    # Confere também que a reauditoria SDD continua aprovando o card final com os links preservados
    aud_final = odisseu.auditar_card({
        "key": "KAN-9901",
        "fields": {"summary": "Integrar animações SVG", "labels": ["investigador", "sdlc", "pronto-para-ia"], "description": desc_enviada},
    })
    assert aud_final["pronto"] is True

    # Confere que `Jira._doc_adf` serializa a URL preservada com `marks` clicável de link
    adf_doc = sdlc_agente._doc_adf(desc_enviada)
    links_adf = [
        no.get("marks", [{}])[0].get("attrs", {}).get("href")
        for par in adf_doc["content"]
        for no in par["content"]
        if any(m.get("type") == "link" for m in (no.get("marks") or []))
    ]
    assert url_ig_1 in links_adf and url_ig_2 in links_adf

    # Caso B: formato `*Vídeo:*` markdown + Caso 3 (apenas faltando label) mantém link intacto no atualizar_card
    url_ig_3 = "https://www.instagram.com/reel/DhNPmdNRp8l/"
    urls_v, linhas_v = odisseu._extrair_links_originais(f"*Vídeo:* {url_ig_3} (Autor Teste)")
    assert urls_v == [url_ig_3] and linhas_v == [f"Vídeo: {url_ig_3} (Autor Teste)"]
    urls_wiki, linhas_wiki = odisseu._extrair_links_originais(f"Origem: [{url_ig_3}|{url_ig_3}|smart-link] (Autor)")
    assert urls_wiki == [url_ig_3] and linhas_wiki == [f"Origem: {url_ig_3} (Autor)"]

    issue_caso3 = {
        "key": "KAN-9902",
        "fields": {
            "summary": "Ajustar soma com link inlineCard",
            "labels": ["sdlc", "pronto-para-ia"],
            "parent": {"key": "KAN-200"},
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {"type": "paragraph", "content": [{"type": "text", "text": "Pedido: ajustar soma"}]},
                    {"type": "paragraph", "content": [{"type": "text", "text": "Origem: "}, {"type": "inlineCard", "attrs": {"url": url_ig_3}}]},
                    {"type": "paragraph", "content": [{"type": "text", "text": "Spec: card"}]},
                    {"type": "paragraph", "content": [{"type": "text", "text": "Nível: 2"}]},
                    {"type": "paragraph", "content": [{"type": "text", "text": "Arquivos: core/calc.py, tests/test_calc.py (novo)"}]},
                    {"type": "paragraph", "content": [{"type": "text", "text": "Aceite: pytest -q tests/test_calc.py"}]},
                    {"type": "paragraph", "content": [{"type": "text", "text": "O QUE: somar"}]},
                    {"type": "paragraph", "content": [{"type": "text", "text": "PASSOS: fazer"}]},
                    {"type": "paragraph", "content": [{"type": "text", "text": "NÃO FAÇA: quebrar"}]},
                ],
            },
        },
    }
    jira3 = JiraFake([issue_caso3])
    res3 = odisseu.processar_card(issue_caso3, jira=jira3, pedir=pedir_que_esquece_link)
    assert res3["status"] == "ajustado"
    assert len(jira3.atualizacoes) == 1 and url_ig_3 in jira3.atualizacoes[0][1]


def test_odisseu_preserva_links_instagram_sem_esquema(tmp_path):
    """Links nus do Instagram (sem https://) devem ser detectados, normalizados e preservados."""
    _registrar_app_demo(tmp_path, nome="investigador", epico="KAN-201")
    bare_1 = "www.instagram.com/reel/AbCdEf123/"
    bare_2 = "instagr.am/p/XyZ987/"
    issue = {
        "key": "KAN-9910",
        "fields": {
            "summary": "Implementar parser de links",
            "labels": ["investigador"],
            "description": f"Instagram: {bare_1} (Autor)\nRef: {bare_2}\n",
        },
    }

    def pedir_drop(prompt, titulo, modelo=None):
        if titulo.startswith("planejar"):
            return {"ok": True, "response": '{"entregas": []}'}
        assert f"https://{bare_1}" in prompt
        assert f"https://{bare_2}" in prompt
        return {
            "ok": True,
            "model": "phi4:14b",
            "task_id": "ai_od_bare",
            "priority": 2,
            "response": json.dumps({
                "conseguiu": True,
                "resumo": "Card padronizado.",
                "descricao_nova": (
                    "Pedido: implementar parser\n"
                    "Spec: card\n"
                    "Nível: 2\n"
                    "Modelo: qwen2.5-coder:7b\n"
                    "Arquivos: core/calc.py, tests/test_kan_9910.py (novo)\n"
                    "Aceite: pytest -q tests/test_kan_9910.py\n\n"
                    "O QUE: normalizar URLs\n"
                    "ASSINATURA: norm(u)\n"
                    "EXEMPLOS: norm('a') == 'a'\n"
                    "CASOS-LIMITE: vazio\n"
                    "PASSOS: ajustar calc\n"
                    "NÃO FAÇA: mexer fora\n"
                ),
            }),
        }

    jira = JiraFake([issue])
    res = odisseu.processar_card(issue, jira=jira, pedir=pedir_drop)
    assert res["status"] == "ajustado"
    desc_final = jira.atualizacoes[0][1]
    assert f"https://{bare_1}" in desc_final
    assert f"https://{bare_2}" in desc_final


def test_auditar_card_espelha_portao_esteira_e_prompt_prometeu(tmp_path, monkeypatch):
    """auditar_card espelha sdlc_validar (novo existente, Aceite sem teste, prompt vazado)
    e _prompt_ajuste ensina processo SDLC + arsenal do Prometeu + arquivos >300 linhas sem test_x.py."""
    from gateway import arena_prometeu, tartaro

    repo = _registrar_app_demo(tmp_path, nome="falador", epico="KAN-202")
    # Cria arquivo grande (>300 linhas) para testar aviso de Nível 3 + EDITAR
    (repo / "core" / "grande.py").write_text("\n".join(f"x_{i} = {i}" for i in range(320)) + "\n")

    # 1. Arquivo existente marcado como (novo) -> reprovado
    card_novo_ex = {
        "key": "KAN-9920",
        "fields": {
            "summary": "Editar calc existente",
            "labels": ["falador", "sdlc", "pronto-para-ia"],
            "description": (
                "Spec: card\nNível: 2\nArquivos: core/calc.py (novo)\nAceite: pytest -q\n"
                "O QUE: x\nPASSOS: y\nNÃO FAÇA: z\n"
            ),
        },
    }
    a1 = odisseu.auditar_card(card_novo_ex)
    assert a1["pronto"] is False
    assert any("já existe" in p for p in a1["problemas"])

    # 2. Aceite cita teste inexistente fora de Arquivos -> reprovado
    card_aceite_falso = {
        "key": "KAN-9921",
        "fields": {
            "summary": "Teste fantasma no aceite",
            "labels": ["falador", "sdlc", "pronto-para-ia"],
            "description": (
                "Spec: card\nNível: 2\nArquivos: core/calc.py\nAceite: pytest -q tests/test_fantasma.py\n"
                "O QUE: x\nPASSOS: y\nNÃO FAÇA: z\n"
            ),
        },
    }
    a2 = odisseu.auditar_card(card_aceite_falso)
    assert a2["pronto"] is False
    assert any("test_fantasma.py" in p for p in a2["problemas"])

    # 3. Texto vazado do prompt -> reprovado
    card_vazado = {
        "key": "KAN-9922",
        "fields": {
            "summary": "Prompt vazado",
            "labels": ["falador", "sdlc", "pronto-para-ia"],
            "description": (
                "texto completo do card contendo obrigatoriamente:\n"
                "Spec: card\nArquivos: core/calc.py\nAceite: pytest -q\n"
                "O QUE: x\nPASSOS: y\nNÃO FAÇA: z\n"
            ),
        },
    }
    a3 = odisseu.auditar_card(card_vazado)
    assert a3["pronto"] is False
    assert any("vazado" in p for p in a3["problemas"])

    # 4. Prompt usa armas ao vivo do Prometeu, proíbe Tártaro, alerta arquivo >300 linhas e não usa test_x.py no exemplo
    monkeypatch.setattr(
        arena_prometeu,
        "armas_por_nivel",
        lambda nivel, padrao=(), **kw: {
            "junior": ["qwen2.5-coder:3b"],
            "pleno": ["qwen2.5-coder:7b"],
            "senior": ["phi4:14b", "qwen2.5-coder:14b"],
        }[nivel],
    )
    monkeypatch.setattr(tartaro, "modelos_no_tartaro", lambda: [{"model": "llama3:8b"}])

    aud_base = odisseu.auditar_card({
        "key": "KAN-9923",
        "fields": {"summary": "Ajustar modulo grande", "labels": ["falador"], "description": "Precisa ajustar grande.py"},
    })
    prompt = odisseu._prompt_ajuste(aud_base, "core/grande.py\ncore/calc.py")
    assert "PROCESSO DA ESTEIRA SDLC & ARSENAL DO PROMETEU" in prompt
    assert "qwen2.5-coder:3b" in prompt
    assert "qwen2.5-coder:7b" in prompt
    assert "phi4:14b" in prompt
    assert "llama3:8b" in prompt and "Tártaro" in prompt
    assert "core/grande.py (320 linhas)" in prompt
    assert "tests/test_kan_9923.py (novo)" in prompt
    assert "Arquivos: caminho1.py, tests/test_x.py" not in prompt
    assert "Aceite: pytest -q tests/test_x.py" not in prompt


def test_odisseu_retry_imediato_corrige_sem_delegar(tmp_path):
    """Se a 1ª tentativa da LLM falhar no portão determinístico, o Odisseu faz 1 retry com o erro exato
    e ajusta o card sem abrir delegação N2."""
    _registrar_app_demo(tmp_path, nome="falador", epico="KAN-203")
    issue = {
        "key": "KAN-9930",
        "fields": {"summary": "Ajustar calc", "labels": ["falador"], "description": "Ajustar soma."},
    }
    chamadas = []

    def pedir_retry(prompt, titulo, modelo=None):
        if titulo.startswith("planejar"):
            return {"ok": True, "response": '{"entregas": []}'}
        chamadas.append(prompt)
        if len(chamadas) == 1:
            return {
                "ok": True,
                "model": "phi4:14b",
                "task_id": "ai_r1",
                "priority": 2,
                "response": json.dumps({
                    "conseguiu": True,
                    "resumo": "tentativa 1",
                    "descricao_nova": (
                        "Pedido: ajustar soma\nSpec: card\nNível: 2\n"
                        "Arquivos: core/calc.py (novo)\nAceite: pytest -q tests/test_kan_9930.py\n"
                        "O QUE: soma\nPASSOS: editar\nNÃO FAÇA: quebrar\n"
                    ),
                }),
            }
        assert "CORREÇÃO OBRIGATÓRIA" in prompt
        assert "já existe" in prompt
        assert "test_kan_9930.py" in prompt
        return {
            "ok": True,
            "model": "phi4:14b",
            "task_id": "ai_r2",
            "priority": 2,
            "response": json.dumps({
                "conseguiu": True,
                "resumo": "corrigido no retry",
                "descricao_nova": (
                    "Pedido: ajustar soma\nSpec: card\nNível: 2\nModelo: qwen2.5-coder:7b\n"
                    "Arquivos: core/calc.py, tests/test_kan_9930.py (novo)\n"
                    "Aceite: pytest -q tests/test_kan_9930.py\n"
                    "O QUE: soma\nASSINATURA: soma(a, b)\nEXEMPLOS: soma(1, 2)==3\n"
                    "CASOS-LIMITE: zero\nPASSOS: editar calc\nNÃO FAÇA: quebrar\n"
                ),
            }),
        }

    jira = JiraFake([issue])
    res = odisseu.processar_card(issue, jira=jira, pedir=pedir_retry)
    assert len(chamadas) == 2
    assert res["status"] == "ajustado"
    assert len(jira.atualizacoes) == 1
    assert db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem='odisseu' AND alvo='KAN-9930'")["n"] == 0


def test_odisseu_reprocessa_delegados_recuperaveis_e_fecha_n2(tmp_path, monkeypatch):
    """Cards delegados por timeout, placeholder ou modelo fraco são reprocessados automaticamente;
    quando o Odisseu resolve em N1, fecha a delegação N2 aberta; quando falha, não duplica N2."""
    from gateway import prometeu

    _registrar_app_demo(tmp_path, nome="falador", epico="KAN-204")
    monkeypatch.setattr(
        prometeu,
        "arma_para_agente",
        lambda ag, **kw: {"modelo": "phi4:14b", "num_ctx": 6144, "temperature": 0.15},
    )

    issues = [
        {"key": "KAN-9940", "fields": {"summary": "Timeout antigo", "labels": ["falador"], "description": "Ajustar soma"}},
        {"key": "KAN-9941", "fields": {"summary": "Placeholder antigo", "labels": ["falador"], "description": "Ajustar soma"}},
        {"key": "KAN-9942", "fields": {"summary": "Modelo fraco antigo", "labels": ["falador"], "description": "Ajustar soma"}},
        {"key": "KAN-9943", "fields": {"summary": "Vago no 14b", "labels": ["falador"], "description": "Fazer algo"}},
        {"key": "KAN-9944", "fields": {"summary": "Esgotou tentativas", "labels": ["falador"], "description": "Ajustar soma"}},
    ]
    d40 = atlas.criar_delegacao(alvo="KAN-9940", titulo="t40", acao_pedida="a", contexto="c", origem="odisseu", app="falador")
    d41 = atlas.criar_delegacao(alvo="KAN-9941", titulo="t41", acao_pedida="a", contexto="c", origem="odisseu", app="falador")
    d42 = atlas.criar_delegacao(alvo="KAN-9942", titulo="t42", acao_pedida="a", contexto="c", origem="odisseu", app="falador")
    d43 = atlas.criar_delegacao(alvo="KAN-9943", titulo="t43", acao_pedida="a", contexto="c", origem="odisseu", app="falador")
    d44 = atlas.criar_delegacao(alvo="KAN-9944", titulo="t44", acao_pedida="a", contexto="c", origem="odisseu", app="falador")

    odisseu._salvar_card(
        card_key="KAN-9940", app="falador", titulo="Timeout antigo", nota_antes=20, nota_depois=20,
        problemas=["falta Spec"], status="delegado", resumo_acao="Delegado ao N2 após falha na fila: timed out",
        modelo="phi4:14b", delegacao_id=d40["delegacao_id"],
    )
    odisseu._salvar_card(
        card_key="KAN-9941", app="falador", titulo="Placeholder antigo", nota_antes=20, nota_depois=55,
        problemas=["caminho placeholder inválido: tests/test_x.py"], status="delegado",
        resumo_acao="Delegado ao N2: Reescrita da LLM local não atingiu o padrão (placeholder)",
        modelo="qwen2.5-coder:14b", delegacao_id=d41["delegacao_id"],
    )
    odisseu._salvar_card(
        card_key="KAN-9942", app="falador", titulo="Modelo fraco antigo", nota_antes=20, nota_depois=20,
        problemas=["falta Spec"], status="delegado", resumo_acao="Delegado ao N2: O pedido é vago.",
        modelo="qwen2.5-coder:7b", delegacao_id=d42["delegacao_id"],
    )
    odisseu._salvar_card(
        card_key="KAN-9943", app="falador", titulo="Vago no 14b", nota_antes=20, nota_depois=20,
        problemas=["falta Spec"], status="delegado", resumo_acao="Delegado ao N2: O pedido é vago.",
        modelo="phi4:14b", delegacao_id=d43["delegacao_id"],
    )
    # Simula tentativas == MAX_TENTATIVAS_REPROCESSAR
    for _ in range(odisseu.MAX_TENTATIVAS_REPROCESSAR):
        odisseu._salvar_card(
            card_key="KAN-9944", app="falador", titulo="Esgotou tentativas", nota_antes=20, nota_depois=20,
            problemas=["falta Spec"], status="delegado", resumo_acao="Delegado ao N2 após falha na fila: timed out",
            modelo="qwen2.5-coder:7b", delegacao_id=d44["delegacao_id"],
        )

    def pedir_ok(prompt, titulo, modelo=None):
        key_num = "9940" if "KAN-9940" in titulo else "9941" if "KAN-9941" in titulo else "9942"
        return {
            "ok": True, "model": "phi4:14b", "task_id": f"ai_{key_num}", "priority": 2,
            "response": json.dumps({
                "conseguiu": True,
                "resumo": f"Resolvido {key_num}",
                "descricao_nova": (
                    f"Pedido: ajustar soma {key_num}\nSpec: card\nNível: 2\n"
                    f"Arquivos: core/calc.py, tests/test_kan_{key_num}.py (novo)\n"
                    f"Aceite: pytest -q tests/test_kan_{key_num}.py\n"
                    "O QUE: soma\nASSINATURA: soma(a, b)\nEXEMPLOS: soma(1, 2)==3\n"
                    "CASOS-LIMITE: zero\nPASSOS: ajustar calc\nNÃO FAÇA: quebrar\n"
                ),
            }),
        }

    jira = JiraFake(issues)
    r = odisseu.rodar_ciclo(max_cards=10, jira=jira, pedir=pedir_ok)
    por_key = {x["key"]: x for x in r["resultados"]}
    assert set(por_key) == {"KAN-9940", "KAN-9941", "KAN-9942"}
    assert all(por_key[k]["status"] == "ajustado" for k in ("KAN-9940", "KAN-9941", "KAN-9942"))

    # Delegações N2 dos 3 cards resolvidos foram fechadas automaticamente
    for did in (d40["delegacao_id"], d41["delegacao_id"], d42["delegacao_id"]):
        row = db.one("SELECT status, resolucao FROM atlas_delegacoes WHERE delegacao_id=?", (did,))
        assert row["status"] == "concluida"
        assert "Auto-resolvido pelo Odisseu (N1)" in (row["resolucao"] or "")

    # Reavaliar card que continua falhando reaproveita delegação existente em vez de duplicar
    res_dup = odisseu.processar_card(
        issues[3],
        jira=jira,
        pedir=lambda p, t, modelo=None: {"ok": True, "model": "phi4:14b", "response": json.dumps({"conseguiu": False, "motivo_delegacao": "Continua vago."})},
    )
    assert res_dup["status"] == "delegado"
    assert res_dup["delegacao_id"] == d43["delegacao_id"]
    assert db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem='odisseu' AND alvo='KAN-9943'")["n"] == 1


