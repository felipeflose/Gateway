"""Testes verificáveis das correções do Conselho N2 (26/12/2026)."""
from __future__ import annotations

import heapq
import time

from fastapi.testclient import TestClient

from gateway import (
    ai_queue,
    caronte,
    catalog,
    config,
    db,
    iris,
    main,
    mnemosine,
    prometeu,
    quiron_memoria,
    semideuses,
    tartaro,
)


def test_prometeu_nao_pune_modelo_recusado_por_nao_estar_no_ssd():
    agora = time.time()
    db.garantir_modelo("qwen2.5vl:3b")
    for i in range(6):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, model, kind, priority, status, created_at, duration_s, error) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (f"t_ssd_{i}", "gateway", "visao", "qwen2.5vl:3b", "chat", 1, "failed", agora - 60, 0.2,
             "modelo 'qwen2.5vl:3b' não está no SSD, não tem as 6 provas e quem pediu não tem prioridade do Zeus para baixar"),
        )
    s = prometeu.coletar_saude(agora=agora, instalados_override=["qwen3:1.7b"])
    assert not any(f["model"] == "qwen2.5vl:3b" for f in s["fracos"])
    assert s["modelos_fracos"] == 0


def test_iris_fatia_esperando_outra_nao_viola_sla():
    class _FakeJira:
        def buscar_todos(self, jql):
            if "issuetype = Epic" in jql:
                return [{"key": "KAN-2397", "fields": {"summary": "Épico Íris", "issuetype": {"name": "Epic"},
                                                       "labels": ["iris/prioridade-total"], "status": {"name": "Tarefas pendentes"}}}]
            return [
                {"key": "KAN-9001", "fields": {"summary": "1ª fatia", "issuetype": {"name": "Task"},
                                               "labels": ["gateway", "sdlc", "iris/prioridade-total"],
                                               "parent": {"key": "KAN-2397"}, "status": {"name": "Tarefas pendentes"},
                                               "description": "Spec: primeira fatia"}},
                {"key": "KAN-9002", "fields": {"summary": "[gateway] Parte que mexe em x.py", "issuetype": {"name": "Task"},
                                               "labels": ["gateway", "sdlc", "fatia"],
                                               "parent": {"key": "KAN-2397"}, "status": {"name": "Tarefas pendentes"},
                                               "description": "Depende de: KAN-9001\nFatia de: KAN-9001"}},
            ]

    iris.marcar_assumido("KAN-9001", app="gateway", titulo="1ª fatia", epico="KAN-2397")
    res = iris.rodar_ciclo(jira=_FakeJira(), acionar_odisseu=False)
    assert res["ok"] is True
    c2 = iris.obter_card("KAN-9002")
    assert c2["odisseu_status"] == "aguardando_fatia"
    assert c2["ciclos_sem_resposta"] == 0
    assert res["saude"]["sem_comentario_sla"] == 0
    assert res["saude"]["cobertura_sla_pct"] == 100.0


def test_caronte_reconhece_ariadne_e_http_admin_e_catalogo_desligado(monkeypatch):
    r = tartaro.registrar_erro(origem="ariadne", agente="ariadne", acao_origem="orientar",
                               erro_bruto="orientar: agy sem cota", capturar_infra=False)
    linha = db.one("SELECT * FROM tartaro_erros WHERE erro_id=?", (r["erro_id"],))
    assert linha["solicitante"] == "ariadne"
    assert linha["explicacao"] and linha["explicacao"].startswith("ariadne pediu ou fez orientar")

    class _Fora:
        def request(self, *a, **k):
            import httpx
            raise httpx.ConnectError("sem OpenMetadata")

    monkeypatch.setattr(catalog, "om", lambda: _Fora())
    monkeypatch.setattr(mnemosine, "desligado_de_proposito", lambda: True)
    client = TestClient(main.app)
    resp = client.get("/v1/catalog/om/system/version", headers={"Authorization": f"Bearer {config.ADMIN_TOKEN}"})
    assert resp.status_code == 503
    ev = db.one("SELECT app, status FROM audit_events WHERE module='http' AND target='/v1/catalog/om/system/version' ORDER BY id DESC")
    assert ev["app"] == "gateway"
    assert ev["status"] == "warn"


def test_semideus_ignora_fila_app_acumulada_quando_talos_desligou_app():
    agora = time.time()
    db.kv_set("talos_apps_desligados", {"labels": ["com.flose.investigador"], "vazio_desde": None})
    fake_db = lambda db_name, now: {
        "banco": db_name,
        "jobs_por_status": {"recebido": 6, "baixando": 2},
        "jobs_travados": [{"job_id": "abc", "status": "baixando", "idade_min": 120.0}],
        "erros_recentes": [],
        "jobs_transitorios": [],
    }
    saude = semideuses.inspecionar_saude_app("investigador", db_reader=fake_db, agora=agora)
    assert not any(a["tipo"] == "fila_app_acumulada" for a in saude["achados"])
    db.kv_set("talos_apps_desligados", None)
    saude2 = semideuses.inspecionar_saude_app("investigador", db_reader=fake_db, agora=agora)
    assert any(a["tipo"] == "fila_app_acumulada" for a in saude2["achados"])


def test_ai_queue_afinidade_mesmo_modelo_na_mesma_prioridade():
    q = ai_queue.AIQueue(ollama_url="http://127.0.0.1:11434")
    q._last_model = "nomic-embed-text:latest"
    t1 = ai_queue.Task(priority=-1, seq=1, task_id="t1", app="falador", category="gen", title="g", model="qwen2.5-coder:14b", kind="generate", payload={})
    t2 = ai_queue.Task(priority=-1, seq=2, task_id="t2", app="falador", category="emb", title="e", model="nomic-embed-text:latest", kind="embed", payload={})
    t3 = ai_queue.Task(priority=-2, seq=3, task_id="t3", app="falador", category="urg", title="u", model="qwen3:1.7b", kind="generate", payload={})
    q._heap = [t1, t2]
    heapq.heapify(q._heap)
    # Na mesma prioridade (-1), prefere o modelo já carregado para evitar troca
    assert q._escolher_proxima_no_lock().task_id == "t2"
    # Mas prioridade mais alta (-2) sempre passa na frente
    q._heap = [t1, t2, t3]
    heapq.heapify(q._heap)
    assert q._escolher_proxima_no_lock().task_id == "t3"


def test_semideus_nao_cancela_nem_alerta_fila_quando_modo_calor_ativo(monkeypatch):
    agora = time.time()
    db.kv_set("talos_modo_calor", {"ativo": True, "temp_c": 82.0})
    try:
        canceladas = []
        q = ai_queue.AIQueue(start_worker=False)
        try:
            t = ai_queue.Task(priority=1, seq=1, task_id="ai_calor_1", app="investigador", category="investigador",
                              title="Perseu", model="qwen2.5vl:3b", kind="generate", payload={},
                              created_at=agora - 3600)
            q._heap = [t]
            q._tasks[t.task_id] = t
            monkeypatch.setattr(q, "cancel", lambda tid, **kw: canceladas.append(tid) or True)
            monkeypatch.setattr(ai_queue, "get_queue", lambda: q)
            assert semideuses._limpar_tarefas_presas_app("investigador") == 0
            assert canceladas == []
            fake_db = lambda db_name, now: {
                "banco": db_name,
                "jobs_por_status": {"recebido": 7},
                "jobs_travados": [{"job_id": "b2f", "status": "vendo_frames", "idade_min": 600.0}],
                "erros_recentes": [],
                "jobs_transitorios": ["fc81"],
            }
            saude = semideuses.inspecionar_saude_app("investigador", db_reader=fake_db, agora=agora)
            tipos = {a["tipo"] for a in saude["achados"]}
            assert "fila_app_acumulada" not in tipos
            assert "conexao_gateway_transitoria" not in tipos
        finally:
            q._http.close()
    finally:
        db.kv_set("talos_modo_calor", None)


def test_quiron_trocas_1h_ignora_whisper_e_falha_sem_carregar(tmp_path):
    agora = 1_800_000_000.0
    for tid, model, st, err, dt in [
        ("w1", "phi4:14b", "completed", None, -500),
        ("w2", "whisper-large-v3-turbo", "completed", None, -400),
        ("w3", "qwen2.5vl:3b", "failed", "modelo 'qwen2.5vl:3b' não está no SSD", -300),
        ("w4", "phi4:14b", "completed", None, -200),
    ]:
        db.garantir_modelo(model)
        db.execute(
            "INSERT INTO ai_tasks(task_id, category, model, status, created_at, started_at, error) VALUES(?,?,?,?,?,?,?)",
            (tid, "teste", model, st, agora + dt, agora + dt, err),
        )
    assert quiron_memoria._trocas_1h(agora) == 0
