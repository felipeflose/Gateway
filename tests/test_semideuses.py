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


def test_catalogo_5_semideuses_e_fallback():
    assert set(semideuses.SEMIDEUSES) == {"falador", "investigador", "pilulas", "obsidian-graph", "gateway"}
    nomes = {k: v["nome"] for k, v in semideuses.SEMIDEUSES.items()}
    assert nomes == {
        "falador": "Orfeu",
        "investigador": "Perseu",
        "pilulas": "Pégaso",
        "obsidian-graph": "Dédalo",
        "gateway": "Quíron",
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
            "Arquivos: core/audio.py\n"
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
        "Arquivos: core/audio.py\n"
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
