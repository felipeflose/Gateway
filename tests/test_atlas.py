"""Testes do agente Atlas (fila de IA P0, coleta de erros, autocura, diagnóstico LLM, APIs e HTML)."""
from __future__ import annotations

import json
import time
from concurrent.futures import Future
from pathlib import Path

from fastapi.testclient import TestClient

from gateway import atlas, audit, db, main, sdlc


class JiraFalso:
    def __init__(self):
        self.comentarios = []

    def comentar(self, key, texto):
        self.comentarios.append((key, texto))


def _garantir_app(nome="falador"):
    db.execute(
        "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, '{}', 'active', 0, 0)",
        (nome,),
    )


def test_atlas_submete_na_fila_com_prioridade_maxima_p0(monkeypatch):
    chamadas = []

    class WorkerVivo:
        def is_alive(self):
            return True

    class FilaFake:
        _worker = WorkerVivo()

        def installed_models(self):
            return [{"name": "qwen2.5-coder:14b"}]

        def submit(self, app, **kwargs):
            chamadas.append((app, kwargs))
            fut = Future()
            fut.set_result({"response": '{"causa_raiz":"ok"}'})
            t = type("TaskFake", (), {"task_id": "ai_atlas_p0", "priority": kwargs["priority"], "future": fut})()
            return t

    monkeypatch.setattr(atlas.ai_queue, "get_queue", lambda: FilaFake())
    res = atlas.pedir_llm("teste prompt", "erro KAN-1")

    assert res["ok"] is True
    assert res["priority"] == 0  # P0 = prioridade máxima!
    assert res["task_id"] == "ai_atlas_p0"
    assert len(chamadas) == 1
    app_arg, kw = chamadas[0]
    assert app_arg["admin"] is True
    assert kw["priority"] == 0
    assert kw["category"] == "atlas"
    assert kw["caller"] == "atlas"


def test_atlas_recusa_resposta_vazia_da_fila(monkeypatch):
    class WorkerVivo:
        def is_alive(self):
            return True

    class FilaVazia:
        _worker = WorkerVivo()

        def installed_models(self):
            return [{"name": "qwen2.5-coder:14b"}]

        def submit(self, app, **kwargs):
            fut = Future()
            fut.set_result(None)
            return type("TaskFake", (), {"task_id": "ai_vazia", "priority": 0, "status": "queued", "error": None, "future": fut})()

    monkeypatch.setattr(atlas.ai_queue, "get_queue", lambda: FilaVazia())
    res = atlas.pedir_llm("teste", "erro vazio")
    assert res["ok"] is False
    assert "resposta vazia" in res["error"]


def test_coletar_erros_cobre_todas_as_fontes(tmp_path, monkeypatch):
    _garantir_app("falador")
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    # 1. Execução falha e segurança
    db.kv_set("sdlc_execucoes", [
        {"key": "KAN-10", "app": "falador", "status": "falhou", "motivo": "pytest falhou", "modelo": "qwen2.5-coder:7b"},
        {"key": "KAN-11", "app": "falador", "status": "falhou_seguranca", "motivo": "segredo detectado"},
        {"key": "KAN-12", "app": "falador", "status": "aplicado", "motivo": ""},
    ])
    # 2. Demandas puladas e incompletas
    db.kv_set("sdlc_ultima_rodada", {
        "demandas": [
            {"key": "KAN-20", "app": "", "situacao": "card incompleto: falta Aceite, Arquivos"},
            {"key": "KAN-21", "app": "demo", "situacao": "pulado: app demo sem bloco sdlc no manifesto"},
        ]
    })
    # 3. Evento de auditoria com erro
    audit.record("sdlc", "erro", app="falador", target="KAN-30", status="erro", error="timeout na fila")
    # 4. Partes falhando recorrentemente
    db.kv_set("sdlc_partes", [
        {"alvo": "KAN-40", "modelo": "qwen2.5-coder:7b", "ok": False, "erro": "formato invalido"},
        {"alvo": "KAN-40", "modelo": "qwen2.5-coder:7b", "ok": False, "erro": "formato invalido"},
    ])
    # 5. Estado travado sem tarefa ativa
    db.kv_set("sdlc_agora", {
        "app": "falador", "alvo": "KAN-50", "etapa": "coder", "quando": time.time() - 5000,
    })
    # 6. Worktree órfão de card já aplicado
    wt = tmp_path / "sdlc" / "falador" / "KAN-12"
    wt.mkdir(parents=True)

    erros = atlas.coletar_erros()
    tipos = {e["tipo"] for e in erros}
    assert {"execucao_falha", "seguranca", "demanda_incompleta", "demanda_pulada",
            "auditoria", "parte_falha", "esteira_travada", "worktree_orfao"} <= tipos


def test_autocura_destrava_estado_e_remove_worktree_orfao(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    db.kv_set("sdlc_execucoes", [{"key": "KAN-99", "app": "falador", "status": "aplicado"}])
    db.kv_set("sdlc_agora", {"app": "falador", "alvo": "KAN-50", "etapa": "tech_lead", "quando": time.time() - 5000})
    wt = tmp_path / "sdlc" / "falador" / "KAN-99"
    wt.mkdir(parents=True)

    res = atlas.rodar_ciclo(max_erros=5, pedir=lambda *a, **k: {"ok": True, "response": "{}"})
    assert res["ok"] is True
    assert db.kv_get("sdlc_agora")["etapa"] == "parado"
    assert not wt.exists()
    rows = db.query("SELECT tipo, status FROM atlas_ocorrencias")
    assert all(r["status"] == "autocura" for r in rows)


def test_tratamento_llm_grava_perfil_comenta_jira_e_e_idempotente(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    _garantir_app("falador")
    db.kv_set("sdlc_execucoes", [
        {"key": "KAN-77", "app": "falador", "status": "falhou", "motivo": "formato JSON indevido", "modelo": "qwen2.5-coder:7b"},
    ])
    chamadas_llm = []

    def pedir_fake(prompt, titulo, modelo=None):
        chamadas_llm.append(titulo)
        return {
            "ok": True,
            "model": "qwen2.5-coder:14b",
            "task_id": "ai_fake_p0",
            "priority": 0,
            "response": json.dumps({
                "causa_raiz": "O modelo 7b devolveu JSON em vez de blocos de arquivo.",
                "acao_sugerida": "Reforçar no cabeçalho da spec que a resposta nunca é JSON.",
                "aviso_modelo": "Nunca responda em JSON; use apenas blocos === arquivo ===",
                "melhoria_esteira": "Validar resposta antes de tentar parsear EDITAR.",
                "comentario_jira": "O modelo respondeu em JSON. Reforce o formato na spec.",
            }),
        }

    j = JiraFalso()
    r1 = atlas.rodar_ciclo(max_erros=5, pedir=pedir_fake, jira=j)
    assert r1["ok"] is True
    assert r1["estado"]["tratados_na_rodada"] == 1
    assert len(chamadas_llm) == 1
    assert len(j.comentarios) == 1 and j.comentarios[0][0] == "KAN-77" and "[Atlas · P0]" in j.comentarios[0][1]

    # Regra injetada no perfil do modelo que falhou (sem embutir KAN-xxx no aviso para deduplicar)
    perfis = db.kv_get("sdlc_perfis") or {}
    assert "qwen2.5-coder:7b" in perfis
    assert any("Atlas: " in a["aviso"] and "KAN-77" in a["prova"] for a in perfis["qwen2.5-coder:7b"]["avisos"])

    # Segunda rodada não reprocessa o mesmo erro (idempotente)
    r2 = atlas.rodar_ciclo(max_erros=5, pedir=pedir_fake, jira=j)
    assert r2["estado"]["tratados_na_rodada"] == 0
    assert len(chamadas_llm) == 1


def test_analisar_melhorias_persiste_plano():
    def pedir_fake(prompt, titulo, modelo=None):
        return {
            "ok": True,
            "model": "qwen2.5-coder:14b",
            "task_id": "ai_mel_p0",
            "priority": 0,
            "response": json.dumps([
                {"titulo": "Ativar validação de spec", "area": "spec", "prioridade": "alta",
                 "problema": "Cards sem Aceite travam fila", "acao": "Ligar GATEWAY_SDLC_VALIDAR=1"},
            ]),
        }

    res = atlas.analisar_melhorias(pedir=pedir_fake)
    assert res["ok"] is True
    assert len(res["itens"]) == 1
    assert res["itens"][0]["titulo"] == "Ativar validação de spec"
    assert db.kv_get(atlas.KV_MELHORIAS)["itens"][0]["area"] == "spec"


def test_rotas_api_atlas_e_panel_html(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    cl = TestClient(main.app)
    # Público funciona
    r_pub = cl.get("/v1/atlas")
    assert r_pub.status_code == 200
    assert r_pub.json()["estado"]["prioridade"] == 0

    # Admin exige token
    assert cl.get("/v1/admin/atlas").status_code == 401
    hdr = {"Authorization": "Bearer admin-test"}
    assert cl.get("/v1/admin/atlas", headers=hdr).status_code == 200

    # Pausar e retomar
    assert cl.post("/v1/admin/atlas/pausar", headers=hdr).json()["pausado"] is True
    assert atlas.pausado() is True
    assert cl.post("/v1/admin/atlas/retomar", headers=hdr).json()["pausado"] is False

    # Rodar síncrono sem erros
    monkeypatch.setattr(atlas, "pedir_llm", lambda *a, **k: {"ok": True, "response": "[]", "model": "qwen2.5-coder:14b", "priority": 0})
    r_run = cl.post("/v1/admin/atlas/rodar?sync=1", headers=hdr)
    assert r_run.status_code == 200 and r_run.json()["ok"] is True

    # HTML do Gateway contém a aba e os controles do Atlas
    html = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()
    for trecho in (
        '["atlas","🏛️ Atlas"]',
        "async atlas(v){",
        "/v1/admin/atlas",
        "/v1/admin/atlas/rodar",
        "/v1/admin/atlas/melhorias",
        "/v1/admin/atlas/delegacoes",
        "Delegações do Atlas → Agente N2",
        "AO VIVO — O que o Atlas está fazendo agora",
        "atlas-live",
        "Solução do Atlas",
        "Delegação → N2",
        "% Solução do N2",
        "P0",
    ):
        assert trecho in html

    # Estado inclui feed ao vivo e passos recentes
    body = cl.get("/v1/atlas").json()
    assert "ao_vivo" in body and "status" in body["ao_vivo"]
    assert "passos" in body and len(body["passos"]) >= 1


def test_atlas_delega_automaticamente_e_n2_conclui_resolvendo_ocorrencia(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    _garantir_app("falador")
    db.kv_set("sdlc_execucoes", [
        {"key": "KAN-301", "app": "falador", "status": "falhou", "motivo": "worktree add status 128"},
    ])

    def pedir_fake(prompt, titulo, modelo=None):
        return {
            "ok": True,
            "model": "qwen2.5-coder:14b",
            "task_id": "ai_del_p0",
            "priority": 0,
            "response": json.dumps({
                "causa_raiz": "Diretório órfão impediu git worktree add.",
                "acao_sugerida": "Limpar pasta antes de criar worktree.",
                "aviso_modelo": "",
                "melhoria_esteira": "Limpar worktree órfão em sdlc.preparar().",
                "comentario_jira": "Worktree preso detectado.",
                "delegar_n2": True,
                "tarefa_n2_titulo": "Proteger sdlc.preparar contra pasta órfã",
                "tarefa_n2_acao": "Adicionar limpeza segura antes de git worktree add em gateway/sdlc.py",
                "tarefa_n2_arquivos": "gateway/sdlc.py, tests/test_sdlc_agente.py",
            }),
        }

    r = atlas.rodar_ciclo(max_erros=3, pedir=pedir_fake, jira=JiraFalso())
    assert r["ok"] is True
    did = r["resultados"][0]["delegacao_id"]
    assert did is not None

    # Verifica pela API
    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}
    pendentes = cl.get("/v1/atlas/delegacoes?status=pendente").json()["delegacoes"]
    assert len(pendentes) == 1
    assert pendentes[0]["delegacao_id"] == did
    assert pendentes[0]["titulo"] == "Proteger sdlc.preparar contra pasta órfã"

    # Agente N2 conclui a delegação -> ocorrência vinculada vira 'resolvido' automaticamente
    up = cl.post(
        f"/v1/admin/atlas/delegacoes/{did}",
        headers=hdr,
        json={"status": "concluida", "resolucao": "Corrigido em gateway/sdlc.py com teste verde."},
    )
    assert up.status_code == 200 and up.json()["status"] == "concluida"
    assert cl.get("/v1/atlas/delegacoes?status=pendente").json()["delegacoes"] == []
    oc = db.one("SELECT status FROM atlas_ocorrencias WHERE alvo='KAN-301'")
    assert oc["status"] == "resolvido"


def test_metricas_eficiencia_atlas_e_n2():
    _garantir_app("falador")
    # 4 ocorrências: 1 autocura, 1 tratado sozinho, 2 delegadas (1 concluída pelo N2, 1 pendente)
    for eid, st in (("e1", "autocura"), ("e2", "tratado"), ("e3", "tratado"), ("e4", "tratado")):
        db.execute(
            "INSERT INTO atlas_ocorrencias(erro_id, tipo, app, alvo, severidade, resumo, status, tentativas, criado_em, atualizado_em) "
            "VALUES(?, 'execucao_falha', 'falador', ?, 'alta', 'x', ?, 1, 1, 1)",
            (eid, f"KAN-{eid}", st),
        )
    d1 = atlas.criar_delegacao(alvo="KAN-e3", titulo="Fix e3", acao_pedida="corrigir", erro_id="e3", app="falador")
    atlas.criar_delegacao(alvo="KAN-e4", titulo="Fix e4", acao_pedida="corrigir", erro_id="e4", app="falador")
    atlas.atualizar_delegacao(d1["delegacao_id"], status="concluida", resolucao="resolvido com teste")

    ef = atlas.metricas_eficiencia()
    assert ef["total_ocorrencias"] == 4
    assert ef["atlas_resolveu_sozinho"] == 2
    assert ef["solucao_atlas_pct"] == 50.0
    assert ef["ocorrencias_delegadas"] == 2
    assert ef["delegacao_n2_pct"] == 50.0
    assert ef["n2_total"] == 2
    assert ef["n2_concluidas"] == 1
    assert ef["solucao_n2_pct"] == 50.0

    from gateway import sdlc_metricas
    prom = sdlc_metricas.exportar_prometheus()
    assert "atlas_solucao_atlas_pct 50.0" in prom
    assert "atlas_delegacao_n2_pct 50.0" in prom
    assert "atlas_solucao_n2_pct 50.0" in prom


def test_listar_delegacoes_prioriza_critica_mesmo_com_muitas_altas():
    d_crit = atlas.criar_delegacao(alvo="crit:antiga", titulo="Critica", acao_pedida="x", prioridade="critica")["delegacao_id"]
    db.execute("UPDATE atlas_delegacoes SET atualizado_em = 10 WHERE delegacao_id = ?", (d_crit,))
    for i in range(6):
        did = atlas.criar_delegacao(alvo=f"alta:{i}", titulo=f"Alta {i}", acao_pedida="x", prioridade="alta")["delegacao_id"]
        db.execute("UPDATE atlas_delegacoes SET atualizado_em = ? WHERE delegacao_id = ?", (1000 + i, did))
    res = atlas.listar_delegacoes(status="pendente", limit=3)
    assert res[0]["delegacao_id"] == d_crit


def test_atlas_deduplica_perfil_entre_cards_e_ignora_erro_infra(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    _garantir_app("falador")

    def pedir_regra(prompt, titulo, modelo=None):
        return {
            "ok": True,
            "model": "qwen2.5-coder:14b",
            "task_id": "ai_dedup",
            "priority": 0,
            "response": json.dumps({
                "causa_raiz": "Resposta sem bloco EDITAR",
                "acao_sugerida": "Usar blocos oficiais",
                "aviso_modelo": "Sempre fechar === fim ===",
                "melhoria_esteira": "",
                "comentario_jira": "",
            }),
        }

    j = JiraFalso()
    for key in ("KAN-101", "KAN-102"):
        r = atlas.tratar_erro(
            {
                "erro_id": atlas._erro_id("execucao_falha", key, "formato invalido"),
                "tipo": "execucao_falha",
                "alvo": key,
                "severidade": "alta",
                "resumo": f"{key}: bloco sem fim",
                "app": "falador",
                "modelo_erro": "qwen2.5-coder:7b",
                "detalhe": "formato invalido",
            },
            pedir=pedir_regra,
            jira=j,
        )
        assert r["status"] == "tratado"

    # Erro de infra (SSD/timeout) não deve poluir perfil do modelo
    atlas.tratar_erro(
        {
            "erro_id": atlas._erro_id("execucao_falha", "KAN-103", "ssd timeout"),
            "tipo": "execucao_falha",
            "alvo": "KAN-103",
            "severidade": "alta",
            "resumo": "KAN-103: timed out aguardando SSD externo",
            "app": "falador",
            "modelo_erro": "qwen2.5-coder:14b",
            "detalhe": "volume externo indisponivel",
        },
        pedir=pedir_regra,
        jira=j,
    )

    perfis = db.kv_get("sdlc_perfis") or {}
    assert len(perfis["qwen2.5-coder:7b"]["avisos"]) == 1
    assert "KAN-101" in perfis["qwen2.5-coder:7b"]["avisos"][0]["prova"]
    assert "qwen2.5-coder:14b" not in perfis


def test_coletar_erros_inclui_falhou_suite_e_filtra_infra_partes_e_adiamentos(tmp_path, monkeypatch):
    _garantir_app("falador")
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    db.kv_set("sdlc_execucoes", [
        {"key": "KAN-201", "app": "falador", "status": "falhou_suite", "motivo": "suite completa falhou: test_x", "modelo": "qwen2.5-coder:7b"},
    ])
    audit.record("sdlc", "falhou_suite", app="falador", target="KAN-201", status="erro", error="suite completa falhou")
    audit.record("sdlc", "infra_adiada", app="falador", target="KAN-202", status="infra_adiada", error="SSD ocupado")
    audit.record("sdlc", "entrada_barrada", app="falador", target="KAN-203", status="entrada_barrada", error="placeholder")
    db.kv_set("sdlc_partes", [
        {"alvo": "KAN-204", "modelo": "qwen2.5-coder:14b", "ok": False, "erro": "timed out aguardando fila"},
        {"alvo": "KAN-205", "modelo": "qwen2.5-coder:14b", "ok": False, "erro": "SSD ocupado / volume externo"},
    ])

    erros = atlas.coletar_erros()
    alvos = {e["alvo"] for e in erros}
    tipos = {e["tipo"] for e in erros}
    assert "KAN-201" in alvos
    assert "execucao_falha" in tipos
    assert "auditoria" not in tipos
    assert "parte_falha" not in tipos


def test_modelos_instalados_fila_le_chave_installed_e_ignora_nvidia(monkeypatch):
    monkeypatch.setitem(atlas._MODELOS_CACHE, "ts", 0.0)
    monkeypatch.setitem(atlas._MODELOS_CACHE, "val", None)
    monkeypatch.setattr(atlas.ai_queue, "get_queue", lambda: (_ for _ in ()).throw(RuntimeError("sem fila")))

    class RespFake:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({
                "installed": [
                    {"name": "nvidia/llama-3.3-nemotron-super-49b-v1"},
                    {"name": "qwen2.5-coder:14b"},
                ]
            }).encode()

    monkeypatch.setattr(atlas.urllib.request, "urlopen", lambda *a, **k: RespFake())
    mods = atlas._modelos_instalados_fila(max_age_s=0.0)
    assert mods == ["qwen2.5-coder:14b"]


def test_erros_aguardando_consistente_acima_de_50_ocorrencias(tmp_path, monkeypatch):
    """estado_completo() e slos_agente() devem bater com rodar_ciclo() mesmo com > 50 ocorrências."""
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    _garantir_app("falador")
    execs = []
    now = time.time()
    for i in range(60):
        key = f"KAN-5{i:02d}"
        execs.append({"key": key, "app": "falador", "status": "falhou", "motivo": f"erro {i}", "modelo": "qwen2.5-coder:7b"})
        eid = atlas._erro_id("execucao_falha", key, f"{key} (falhou): erro {i}")
        db.execute(
            "INSERT INTO atlas_ocorrencias(erro_id, tipo, app, alvo, severidade, resumo, status, tentativas, criado_em, atualizado_em) "
            "VALUES(?, 'execucao_falha', 'falador', ?, 'alta', ?, 'tratado', 1, ?, ?)",
            (eid, key, f"erro {i}", now - 3600 + i, now - 3600 + i),
        )
    db.kv_set("sdlc_execucoes", execs)

    est = atlas.estado_completo()
    assert est["resumo"]["erros_ativos"] == 60
    assert est["resumo"]["erros_aguardando"] == 0
    assert est["controle"]["erros_aguardando"] == 0
    slo_ag = next(s for s in est["slos"] if s["id"] == "erros_aguardando")
    assert slo_ag["valor"] == 0 and slo_ag["ok"] is True
    assert atlas.slos_agente()["nota_slos_pct"] == est["nota_slos_pct"]


def test_parte_falha_nao_muda_id_quando_sobe_contador_nem_entra_em_loop():
    db.kv_set("sdlc_partes", [
        {"alvo": "KAN-2373", "modelo": "phi4:14b", "ok": False, "erro": "NameError: Path is not defined"},
        {"alvo": "KAN-2373", "modelo": "phi4:14b", "ok": False, "erro": "NameError: Path is not defined"},
    ])
    e1 = [e for e in atlas.coletar_erros() if e["tipo"] == "parte_falha"][0]["erro_id"]

    db.kv_set("sdlc_partes", [
        {"alvo": "KAN-2373", "modelo": "phi4:14b", "ok": False, "erro": "NameError: Path is not defined"},
        {"alvo": "KAN-2373", "modelo": "phi4:14b", "ok": False, "erro": "NameError: Path is not defined"},
        {"alvo": "KAN-2373", "modelo": "phi4:14b", "ok": False, "erro": "NameError: Path is not defined"},
        {"alvo": "KAN-2373", "modelo": "phi4:14b", "ok": False, "erro": "NameError: Path is not defined"},
    ])
    e2 = [e for e in atlas.coletar_erros() if e["tipo"] == "parte_falha"][0]["erro_id"]
    assert e1 == e2


def test_sanear_obsoletas_nao_flood_n2_e_metricas_controle(tmp_path, monkeypatch):
    from gateway import arquimedes, sdlc_metricas

    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    _garantir_app("falador")
    now = time.time()

    # Card já aplicado encerra ocorrência e delegação ligada
    db.kv_set("sdlc_execucoes", [{"key": "KAN-600", "app": "falador", "status": "aplicado"}])
    db.execute(
        "INSERT INTO atlas_ocorrencias(erro_id, tipo, app, alvo, severidade, resumo, status, tentativas, criado_em, atualizado_em) "
        "VALUES('e600', 'execucao_falha', 'falador', 'KAN-600', 'alta', 'antigo', 'tratado', 1, ?, ?)",
        (now - 3600, now - 3600),
    )
    d600 = atlas.criar_delegacao(alvo="KAN-600", titulo="Fix 600", acao_pedida="x", erro_id="e600", app="falador")["delegacao_id"]

    # Ocorrência em erro fora dos ativos > 24h vira 'ignorado'; tratado fora > 24h vira 'resolvido'
    db.execute(
        "INSERT INTO atlas_ocorrencias(erro_id, tipo, app, alvo, severidade, resumo, status, tentativas, criado_em, atualizado_em) "
        "VALUES('e_old_err', 'parte_falha', 'falador', 'KAN-601', 'media', '502', 'erro', 1, ?, ?)",
        (now - 90000, now - 90000),
    )
    db.execute(
        "INSERT INTO atlas_ocorrencias(erro_id, tipo, app, alvo, severidade, resumo, status, tentativas, criado_em, atualizado_em) "
        "VALUES('e_old_tr', 'execucao_falha', 'falador', 'KAN-602', 'alta', 'falha', 'tratado', 1, ?, ?)",
        (now - 90000, now - 90000),
    )
    d603 = atlas.criar_delegacao(alvo="KAN-603", titulo="Antiga", acao_pedida="x", prioridade="alta")["delegacao_id"]
    db.execute("UPDATE atlas_delegacoes SET atualizado_em=? WHERE delegacao_id=?", (now - 4 * 86400, d603))

    san = atlas.sanear_obsoletas(agora=now)
    assert san["ocorrencias_resolvidas"] == 2
    assert san["ocorrencias_ignoradas"] == 1
    assert san["delegacoes_fechadas"] == 2
    assert db.one("SELECT status FROM atlas_ocorrencias WHERE erro_id='e600'")["status"] == "resolvido"
    assert db.one("SELECT status FROM atlas_ocorrencias WHERE erro_id='e_old_err'")["status"] == "ignorado"
    assert db.one("SELECT status FROM atlas_delegacoes WHERE delegacao_id=?", (d600,))["status"] == "concluida"
    assert db.one("SELECT status FROM atlas_delegacoes WHERE delegacao_id=?", (d603,))["status"] == "rejeitada"

    # Falha comum de card com delegar_n2=False não cria delegação mesmo tendo 'melhoria' e severidade 'alta'
    def pedir_nao_delega(*a, **k):
        return {
            "ok": True,
            "model": "qwen2.5-coder:7b",
            "task_id": "ai_nd",
            "priority": 0,
            "response": json.dumps({
                "causa_raiz": "Erro pontual no card",
                "acao_sugerida": "Corrigir no card",
                "melhoria_esteira": "Sugestão genérica",
                "delegar_n2": False,
            }),
        }

    r_tr = atlas.tratar_erro(
        {"erro_id": "e700", "tipo": "execucao_falha", "alvo": "KAN-700", "severidade": "alta", "resumo": "falha pontual", "app": "falador"},
        pedir=pedir_nao_delega,
        jira=JiraFalso(),
    )
    assert r_tr["delegacao_id"] is None

    # Ordenação: > 60 delegações pendentes no N2 são contadas de verdade por Arquimedes, e código vem antes de odisseu
    for i in range(65):
        atlas.criar_delegacao(alvo=f"KAN-o{i}", titulo=f"Refinar {i}", acao_pedida="x", prioridade="alta", origem="odisseu")
    d_atlas = atlas.criar_delegacao(alvo="esteira:bug", titulo="Bug código", acao_pedida="x", prioridade="alta", origem="atlas")["delegacao_id"]
    pendentes = atlas.listar_delegacoes(status="pendente", limit=10)
    assert pendentes[0]["delegacao_id"] == d_atlas

    n2_st = arquimedes.status_n2_offline()
    assert n2_st["delegacoes_pendentes"] == 66
    assert n2_st["delegacoes_pendentes_odisseu"] == 65
    assert n2_st["delegacoes_pendentes_codigo"] == 1

    # Métricas de controle + rotas + Prometheus + automação de melhorias
    assert atlas._deve_analisar_melhorias(now) is True
    mc = atlas.metricas_controle(agora=now)
    assert mc["ocorrencias_obsoletas_abertas"] == 0
    assert mc["n2_pendentes_total"] == 66
    prom = sdlc_metricas.exportar_prometheus()
    assert "atlas_ocorrencias_obsoletas_abertas 0" in prom
    assert "atlas_erros_aguardando 0" in prom

    cl = TestClient(main.app)
    hdr = {"Authorization": "Bearer admin-test"}
    assert cl.get("/v1/atlas/metricas").status_code == 200
    assert cl.get("/v1/admin/atlas/metricas", headers=hdr).status_code == 200
    assert cl.post("/v1/admin/atlas/sanear", headers=hdr).status_code == 200
    assert cl.get("/v1/atlas/delegacoes?status=pendente&origem=atlas&limit=5").json()["delegacoes"][0]["delegacao_id"] == d_atlas


def test_atlas_pedir_llm_corta_prompt_gigante_para_caber_no_teto_14b(monkeypatch):
    """Prompts gigantes do Atlas são truncados com cabeça+cauda antes de bater em PedidoGrandeDemais (8192)."""
    enviados = []

    class FakeTask:
        task_id = "ai_trim"
        priority = 0
        status = "completed"
        error = None

        class future:
            @staticmethod
            def result(timeout=None):
                return {"response": "ok"}

    class FakeQ:
        _worker = type("W", (), {"is_alive": staticmethod(lambda: True)})()
        _lock = __import__("threading").RLock()
        _heap = []
        _active = None

        def submit(self, app, **kw):
            enviados.append(kw["payload"]["prompt"])
            return FakeTask()

    monkeypatch.setattr(atlas.ai_queue, "get_queue", lambda: FakeQ())
    from gateway import prometeu
    monkeypatch.setattr(prometeu, "preparar_combate", lambda ag, p, modelo_override=None: ("qwen2.5-coder:14b", p, {"num_ctx": 8192, "temperature": 0.15}, {}))

    r = atlas.pedir_llm("A" * 25000, "KAN-999")
    assert r["ok"] is True
    assert len(enviados[0]) <= 17500
    assert "omitido para caber no limite de contexto" in enviados[0]


def test_espera_estourada_nao_reenvia_por_http_nem_vira_erro(monkeypatch):
    """Fila cheia: o pedido sai da fila e o erro fica para a próxima rodada, sem 'diagnostico_falhou: timed out'."""
    enviados, cancelados, http = [], [], []

    class Demorado(Future):
        def result(self, timeout=None):
            raise TimeoutError

    class Vivo:
        def is_alive(self):
            return True

    class Tarefa:
        task_id = "ai_espera"
        priority = 0
        status = "queued"
        future = Demorado()

    class FilaCheia:
        _worker = Vivo()

        def installed_models(self):
            return [dict(name="qwen2.5-coder:14b")]

        def submit(self, app, **kwargs):
            enviados.append(kwargs)
            return Tarefa()

        def cancel(self, task_id, **kwargs):
            cancelados.append(task_id)
            return True

    def sem_rede(*a, **k):
        http.append(a)
        raise TimeoutError("timed out")

    monkeypatch.setattr(atlas.ai_queue, "get_queue", lambda: FilaCheia())
    monkeypatch.setattr(atlas.urllib.request, "urlopen", sem_rede)
    erro = dict(erro_id="e_fila", tipo="auditoria", alvo="KAN-900", severidade="alta", resumo="x", app=None)

    r = atlas.tratar_erro(erro, jira=JiraFalso())

    assert r["status"] == "adiado"
    assert len(enviados) == 1 and cancelados == ["ai_espera"] and http == []
    assert db.query("SELECT 1 FROM atlas_ocorrencias WHERE erro_id='e_fila'") == []
    assert db.query("SELECT 1 FROM audit_events WHERE action='diagnostico_falhou'") == []
