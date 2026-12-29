"""Testes do agente Cérbero e das correções de deadlock/zumbis da Fila de IA."""
from __future__ import annotations

import heapq
import json
import signal
import time
from concurrent.futures import Future
from pathlib import Path

from fastapi.testclient import TestClient

from gateway import ai_queue, atlas, cerbero, db, macmem, main, sdlc_metricas


def _task(tid, prio=4, cat="sdlc", title="t", model="qwen2.5-coder:14b", age_s=10, blocked=None):
    t = ai_queue.Task(
        priority=prio, seq=1, task_id=tid, app="admin", category=cat, title=title,
        model=model, kind="generate", payload={"prompt": "x"},
        created_at=time.time() - age_s,
    )
    t.blocked_reason = blocked
    if blocked:
        t.mem_wait_start = time.time() - 20
        t.meta["mem_retry_at"] = time.time() + 60
    return t


def test_anti_hol_blocking_e_destravamento_waiting_memory(monkeypatch):
    q = ai_queue.AIQueue(start_worker=False)
    # Tarefa P0 bloqueada por RAM (com retry no futuro) + tarefa P4 livre
    t_big = _task("t_big", prio=0, cat="atlas", model="qwen2.5-coder:14b", blocked="waiting_memory")
    t_small = _task("t_small", prio=4, cat="chat", model="qwen2.5:0.5b", blocked=None)
    t_small.seq = 2
    q._heap = [t_big, t_small]
    heapq.heapify(q._heap)

    # 1. Enquanto t_big está em cooldown de RAM, t_small passa na frente (anti head-of-line blocking!)
    escolhida = q._escolher_proxima_no_lock()
    assert escolhida is t_small
    assert q._heap == [t_big]

    # 2. Quando o cooldown vence e há RAM suficiente, t_big é destravada automaticamente
    t_big.meta["mem_retry_at"] = time.time() - 1
    monkeypatch.setattr(macmem, "estado", lambda **k: {"nivel": 0, "livre_gb": 9.0, "total_gb": 16.0, "swap_gb": 1.0})
    escolhida2 = q._escolher_proxima_no_lock()
    assert escolhida2 is t_big
    assert t_big.blocked_reason is None


def test_retomar_do_banco_descarta_zumbis_internos_mas_mantem_apps_externas():
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('falador', '{}', 'active', 0, 0)")
    db.garantir_modelo("qwen2.5-coder:14b")
    now = time.time()
    for tid, app, cat in (("t_atlas", "admin", "atlas"), ("t_sdlc", "admin", "sdlc"), ("t_fal", "falador", "videos")):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at) "
            "VALUES(?, ?, ?, 'x', 'qwen2.5-coder:14b', 'generate', 0, 'queued', ?)",
            (tid, app, cat, now),
        )
        db.execute("INSERT INTO ai_task_io(task_id, payload, meta, auto_lifecycle) VALUES(?, '{\"prompt\":\"a\"}', '{}', 0)", (tid,))

    q = ai_queue.AIQueue(start_worker=False)
    ids_heap = [t.task_id for t in q._heap]
    assert ids_heap == ["t_fal"]
    assert db.one("SELECT status FROM ai_tasks WHERE task_id='t_atlas'")["status"] == "cancelled"
    assert db.one("SELECT status FROM ai_tasks WHERE task_id='t_sdlc'")["status"] == "cancelled"


def test_cerbero_limpa_duplicadas_e_destrava_fila(monkeypatch):
    q = ai_queue.AIQueue(start_worker=False)
    t1 = _task("dup1", prio=0, cat="atlas", title="Atlas: KAN-1", age_s=100, blocked="waiting_memory")
    t2 = _task("dup2", prio=0, cat="atlas", title="Atlas: KAN-1", age_s=10, blocked="waiting_memory")
    t2.seq = 2
    q._heap = [t1, t2]
    heapq.heapify(q._heap)
    monkeypatch.setattr(cerbero.ai_queue, "get_queue", lambda: q)
    monkeypatch.setattr(macmem, "estado", lambda **k: {"nivel": 0, "livre_gb": 9.0, "total_gb": 16.0, "swap_gb": 1.0})

    a1 = cerbero.limpar_zumbis_fila()
    assert len(a1) >= 1
    assert [t.task_id for t in q._heap] == ["dup2"]  # manteve a mais nova e cancelou a duplicada

    a2 = cerbero.destravar_fila()
    assert len(a2) == 1
    assert q._heap[0].blocked_reason is None


def test_cerbero_mata_zumbis_seguros_e_nunca_toca_em_protegidos():
    ps_fake = (
        "  PID  PPID     ELAPSED    RSS STAT COMMAND\n"
        " 1001     1    02:00:00 100000 S    /opt/homebrew/bin/python -m gateway.main\n"
        " 1002     1    02:00:00 200000 S    postgres: felipeflose gateway_db\n"
        " 1003     1    02:00:00 300000 S    /opt/homebrew/bin/ollama serve\n"
        " 1004     1    02:00:00 150000 S    uvicorn Falador/backend/server:app --port 8051\n"
        " 9001     1    00:15:00  51200 S    /usr/bin/python3 scripts/sdlc_autonomo.py\n"
        " 9002     1    00:45:00 102400 S    /usr/bin/python3 -m pytest /Users/x/.sdlc/Falador/KAN-1/tests\n"
    )
    mortos = []
    acoes = cerbero.cacar_processos_zumbis(ps_stdout=ps_fake, matar_fn=lambda pid, sig: mortos.append((pid, sig)))
    assert mortos == [(9001, signal.SIGTERM), (9002, signal.SIGTERM)]
    assert len(acoes) == 2
    assert all(a["status"] == "autocura" for a in acoes)


def test_cerbero_libera_reservas_vencidas_e_metricas_controle_e_n2():
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('investigador', '{}', 'active', 0, 0)")
    db.garantir_modelo("phi4:14b")
    now = time.time()
    db.execute(
        "INSERT INTO modelo_reservas(id, app, model, motivo, criada_em, ate, fim) VALUES('res_old', 'investigador', 'phi4:14b', 'job', ?, ?, NULL)",
        (now - 3600, now - 600),
    )
    a = cerbero.liberar_reservas_expiradas(agora=now)
    assert len(a) == 1
    assert db.one("SELECT fim FROM modelo_reservas WHERE id='res_old'")["fim"] is not None

    # Delegação do Cérbero para o N2 + conclusão
    d1 = atlas.criar_delegacao(alvo="cerbero:fila", titulo="Otimizar RAM", acao_pedida="ajustar", origem="cerbero")
    atlas.criar_delegacao(alvo="cerbero:zumbis", titulo="Zumbi recorrente", acao_pedida="corrigir", origem="cerbero")
    atlas.atualizar_delegacao(d1["delegacao_id"], status="concluida", resolucao="ajustado")

    mc = cerbero.metricas_controle(agora=now)
    assert mc["autocura_cerbero_pct"] == 100.0
    assert mc["n2_total"] == 2 and mc["n2_concluidas"] == 1
    assert mc["solucao_n2_pct"] == 50.0

    prom = sdlc_metricas.exportar_prometheus()
    assert "cerbero_saude_fila_pct" in prom
    assert "cerbero_autocura_cerbero_pct 100.0" in prom
    assert "cerbero_solucao_n2_pct 50.0" in prom


def test_rotas_api_cerbero_e_panel_html():
    cl = TestClient(main.app)
    r = cl.get("/v1/cerbero")
    assert r.status_code == 200
    body = r.json()
    assert "metricas" in body and "memoria" in body and "fila" in body and "passos" in body

    assert cl.get("/v1/admin/cerbero").status_code == 401
    hdr = {"Authorization": "Bearer admin-test"}
    assert cl.get("/v1/admin/cerbero", headers=hdr).status_code == 200
    assert cl.post("/v1/admin/cerbero/pausar", headers=hdr).json()["pausado"] is True
    assert cl.post("/v1/admin/cerbero/retomar", headers=hdr).json()["pausado"] is False

    html = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()
    for trecho in (
        '["cerbero","🐺 Cérbero"]',
        "async cerbero(v){",
        "/v1/admin/cerbero",
        "cerbero-live",
        "Saúde da Fila",
        "Autocura do Cérbero",
        "Delegações do Cérbero → Agente N2",
        "Maiores consumidores de RAM agora",
    ):
        assert trecho in html


def test_macmem_cabe_respeita_swap_pesado(monkeypatch):
    from gateway import macmem
    # Com swap 5.0 GB, bloqueia modelo pesado (>5 GB) mesmo com 7 GB de páginas inativas
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": 7.0, "wired_gb": 5.0, "swap_gb": 5.0})
    ok_pesado, _ = macmem.cabe(8.4)
    ok_leve, _ = macmem.cabe(2.0)
    assert ok_pesado is False
    assert ok_leve is True


def test_cerbero_anti_dois_modelos_runner_orfao_e_so_delega_se_persistir_critico(monkeypatch):
    from gateway import ai_queue, atlas, macmem
    import threading

    class _TaskFake:
        model = "qwen2.5-coder:7b"

    class _FilaFake:
        def __init__(self, ativo, carregados):
            self._lock = threading.Lock()
            self._active = ativo
            self._heap = []
            self._last_progress = time.time() - 300
            self._carregados = list(carregados)
            self.ejetados = []
            self.evict_all_called = 0

        def loaded_models(self):
            return list(self._carregados)

        def _evict(self, nome):
            self.ejetados.append(nome)
            self._carregados = [m for m in self._carregados if m["name"] != nome]

        def evict_all(self, only_mine=False):
            self.evict_all_called += 1
            self._carregados = []

    # 1. Anti-2-modelos: mantém o modelo ativo (7b) e ejeta o excedente (14b) sem delegar
    q1 = _FilaFake(_TaskFake(), [{"name": "qwen2.5-coder:7b", "size_vram_gb": 4.4}, {"name": "qwen2.5-coder:14b", "size_vram_gb": 8.4}])
    monkeypatch.setattr(ai_queue, "get_queue", lambda: q1)
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": 4.0, "wired_gb": 6.0, "swap_gb": 2.3})

    ac1 = cerbero.gerir_memoria_ram()
    assert q1.ejetados == ["qwen2.5-coder:14b"]
    assert any(a["status"] == "autocura" and "Anti-2-modelos" in a["acao_tomada"] for a in ac1)
    assert atlas.listar_delegacoes(origem="cerbero") == []

    # 2. Runner Ollama órfão (>1 GB há >2 min) sem tarefa ativa -> kill seguro + se RAM continuar crítica delega a Hades
    q2 = _FilaFake(None, [])
    monkeypatch.setattr(ai_queue, "get_queue", lambda: q2)
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {"nivel": 4, "nome": "crítico", "total_gb": 16.0, "livre_gb": 1.8, "wired_gb": 8.0, "swap_gb": 5.2})
    mortos = []
    ps_fake = "PID ELAPSED RSS COMMAND\n7777 05:10 4194304 /opt/homebrew/bin/ollama runner --model /tmp/x\n"
    ac2 = cerbero.gerir_memoria_ram(ps_stdout=ps_fake, matar_fn=lambda pid, sig: mortos.append((pid, sig)))
    assert mortos and mortos[0][0] == 7777
    assert any(a["tipo"] == "zumbi_processo" and a["status"] == "autocura" for a in ac2)
    dels = atlas.listar_delegacoes(origem="cerbero")
    assert len(dels) == 1 and "já tentou liberar RAM" in dels[0]["acao_pedida"]

    # 3. Top consumidores agrupados corretamente
    ps_top = "PID RSS COMMAND\n10 1048576 /Applications/Google Chrome.app/Helper\n11 524288 /opt/homebrew/bin/ollama serve\n"
    top = cerbero.top_consumidores_ram(limit=5, ps_stdout=ps_top)
    assert top[0]["nome"] == "Google Chrome" and top[0]["ram_gb"] == 1.0


def test_cerbero_6_metricas_fila_ia_e_cuidar_das_metricas(monkeypatch):
    from gateway import atlas, macmem
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    db.garantir_modelo("qwen2.5-coder:14b")
    now = time.time()
    # 4 ok + 8 timed out (taxa_sucesso=33.3%, taxa_timeout=66.7%, espera alta)
    for i in range(4):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, started_at, duration_s) "
            "VALUES(?, 'admin', 'sdlc', 'ok', 'qwen2.5-coder:14b', 'generate', 5, 'completed', ?, ?, 180.0)",
            (f"m_ok_{i}", now - 600, now - 400),
        )
    for i in range(8):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, started_at, duration_s, error) "
            "VALUES(?, 'admin', 'atlas', 'to', 'qwen2.5-coder:14b', 'generate', 0, 'failed', ?, ?, 360.1, 'timed out')",
            (f"m_to_{i}", now - 500, now - 100),
        )

    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": 6.0, "wired_gb": 4.0, "swap_gb": 1.0})
    mf = cerbero.metricas_fila_ia(agora=now)
    assert len(mf["slos"]) == 6
    ids = {s["id"] for s in mf["slos"]}
    assert ids == {"taxa_sucesso_24h", "taxa_timeout_24h", "espera_p95_s", "latencia_media_s", "fila_profundidade", "margem_memoria_16gb"}
    assert mf["taxa_timeout_24h_pct"] == 66.7
    assert mf["espera_p95_s"] == 400.0
    assert mf["nota_slos_pct"] < 50.0

    chamou_prometeu = []
    res = cerbero.cuidar_das_metricas(agora=now, prometeu_fn=lambda: (chamou_prometeu.append(1) or {"calibracao": {"novo": "qwen2.5-coder:7b"}}))
    assert len(chamou_prometeu) >= 1
    assert any(d["origem"] == "cerbero" and "slo:" in d["alvo"] for d in atlas.listar_delegacoes(origem="cerbero"))


def test_cerbero_cancela_tarefa_running_travada_e_fecha_stream(monkeypatch):
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('investigador', '{}', 'active', 0, 0)")
    db.garantir_modelo("qwen2.5vl:7b")
    now = time.time()
    q = ai_queue.AIQueue(start_worker=False)

    class _FakeResp:
        def __init__(self):
            self.closed = False

        def close(self):
            self.closed = True

    t = ai_queue.Task(
        priority=4, seq=1, task_id="ai_travada_vis", app="investigador", category="investigador",
        title="ver frames", model="qwen2.5vl:7b", kind="generate", payload={"prompt": "x"},
        status="running", created_at=now - 5000, started_at=now - 4000,
    )
    db.execute(
        "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, started_at) "
        "VALUES('ai_travada_vis', 'investigador', 'investigador', 'ver frames', 'qwen2.5vl:7b', 'generate', 4, 'running', ?, ?)",
        (now - 5000, now - 4000),
    )
    resp = _FakeResp()
    q._tasks[t.task_id] = t
    q._active = t
    q._active_resp = resp
    q._aovivo = {"task_id": t.task_id, "app": "investigador", "model": "qwen2.5vl:7b", "ts": now - (cerbero.STUCK_TASK_S + 120)}

    monkeypatch.setattr(cerbero.ai_queue, "get_queue", lambda: q)
    monkeypatch.setattr(cerbero, "_ejetar_modelo_especifico", lambda q_, m_: True)
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=5: {"nivel": 1, "livre_gb": 6.0, "total_gb": 16.0, "swap_gb": 0.5})

    acoes = cerbero.limpar_zumbis_fila(agora=now)
    assert resp.closed is True
    assert t.status == "cancelled"
    assert db.one("SELECT status FROM ai_tasks WHERE task_id='ai_travada_vis'")["status"] == "cancelled"
    assert any(a["tipo"] == "tarefa_travada" and a["alvo"] == "ai_travada_vis" for a in acoes)


def test_cerbero_nao_mata_sdlc_esperando_em_fila_ativa_ou_apos_sono_e_ceder(monkeypatch):
    """Regressão: SDLC esperando fila ocupada, fila pausada, sono do Mac ou após ceder a vez não é zumbi."""
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    db.garantir_modelo("qwen2.5-coder:7b")
    db.garantir_modelo("qwen2.5-coder:14b")
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=5: {"nivel": 1, "livre_gb": 6.0, "total_gb": 16.0, "swap_gb": 0.5})

    def _gravar_db(t):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at, started_at) "
            "VALUES(?, ?, ?, ?, ?, 'generate', ?, ?, ?, ?)",
            (t.task_id, t.app, t.category, t.title, t.model, t.priority, t.status, t.created_at, t.started_at),
        )

    now = time.time()
    q = ai_queue.AIQueue(start_worker=False)
    monkeypatch.setattr(cerbero.ai_queue, "get_queue", lambda: q)

    # 1) Fila ativa rodando tarefa saudável: SDLC na fila há 35 min esperando vez NÃO pode ser cancelada
    ativo = _task("t_ativo_ok", prio=1, cat="odisseu", title="refinar", model="qwen2.5-coder:14b", age_s=120)
    ativo.status = "running"
    ativo.started_at = now - 60
    t_esp = _task("t_sdlc_esp", prio=5, cat="sdlc", title="", model="qwen2.5-coder:7b", age_s=2100)
    q._tasks[ativo.task_id] = ativo
    q._tasks[t_esp.task_id] = t_esp
    q._active = ativo
    q._aovivo = {"task_id": ativo.task_id, "app": "admin", "model": ativo.model, "ts": now - 2}
    q._heap = [t_esp]
    _gravar_db(ativo)
    _gravar_db(t_esp)

    cerbero.limpar_zumbis_fila(agora=now)
    assert t_esp.status == "queued"
    assert db.one("SELECT status FROM ai_tasks WHERE task_id='t_sdlc_esp'")["status"] == "queued"

    # 2) Fila pausada/retida (_held): SDLC há 35 min NÃO pode ser cancelada
    q._active = None
    q._paused = True
    cerbero.limpar_zumbis_fila(agora=now)
    assert t_esp.status == "queued"

    # 3) Tarefa cedeu a vez (_devolver) há 10s, apesar de created_at antigo (>40 min): NÃO é zumbi
    q._paused = False
    t_cedeu = _task("t_sdlc_cedeu", prio=4, cat="sdlc", title="", model="qwen2.5-coder:7b", age_s=2500)
    t_cedeu.started_at = now - 45
    q._tasks[t_cedeu.task_id] = t_cedeu
    _gravar_db(t_cedeu)
    q._devolver(t_cedeu, t_cedeu.model)
    q._heap = [t_cedeu]
    q._last_progress = now - 2000  # simula fila ociosa antes de verificar só t_cedeu
    cerbero.limpar_zumbis_fila(agora=now)
    assert t_cedeu.status == "queued"

    # 4) Sono do Mac: relógio de parede pula +35 min, mas monotonic() anda só 5s -> NÃO pode cancelar
    relogio = {"wall": now, "mono": time.monotonic()}
    monkeypatch.setattr(ai_queue.time, "time", lambda: relogio["wall"])
    monkeypatch.setattr(ai_queue.time, "monotonic", lambda: relogio["mono"])
    monkeypatch.setattr(cerbero.time, "time", lambda: relogio["wall"])
    monkeypatch.setattr(cerbero.time, "monotonic", lambda: relogio["mono"])
    t_sono = ai_queue.Task(
        priority=4, seq=9, task_id="t_sdlc_sono", app="admin", category="sdlc",
        title="", model="qwen2.5-coder:7b", kind="generate", payload={"prompt": "x"},
        created_at=relogio["wall"],
    )
    q._tasks[t_sono.task_id] = t_sono
    q._heap = [t_sono]
    _gravar_db(t_sono)
    relogio["wall"] += 2100.0
    relogio["mono"] += 5.0
    cerbero.limpar_zumbis_fila()
    assert t_sono.status == "queued"
    assert db.one("SELECT status FROM ai_tasks WHERE task_id='t_sdlc_sono'")["status"] == "queued"

    # 5) Zumbi real (fila parada, não retida, >30 min acordado sem andar) continua sendo cancelada
    t_zumbi = _task("t_sdlc_zumbi", prio=5, cat="sdlc", title="", model="qwen2.5-coder:7b", age_s=2100)
    t_zumbi.created_at = relogio["wall"] - 2100
    q._tasks[t_zumbi.task_id] = t_zumbi
    q._heap = [t_zumbi]
    _gravar_db(t_zumbi)
    cerbero.limpar_zumbis_fila(agora=relogio["wall"])
    assert t_zumbi.status == "cancelled"
    assert db.one("SELECT error FROM ai_tasks WHERE task_id='t_sdlc_zumbi'")["error"] == "Cérbero: tarefa zumbi (>30 min)"


def test_cerbero_persiste_cooldown_pull_no_banco_apos_reinicio(monkeypatch):
    from gateway import hestia
    cerbero._COOLDOWN_PULL_FALHA.clear()
    monkeypatch.setattr(cerbero, "_estimar_tamanho_gb_arma", lambda mod: 2.0)
    monkeypatch.setattr(
        hestia, "garantir_espaco_para_arma",
        lambda mod, tam, **kw: {"ok": False, "detalhe": "SSD em 19 GB"},
    )
    r1 = cerbero.preparar_e_instalar_arma("qwen2.5-coder:3b", instalados_override=[], sincrono=False)
    assert r1["status"] == "sem_espaco_ssd"
    # Simula reinício limpando memória RAM: DB preserva o cooldown
    cerbero._COOLDOWN_PULL_FALHA.clear()
    monkeypatch.setattr(hestia, "garantir_espaco_para_arma", lambda *a, **k: (_ for _ in ()).throw(AssertionError("não deveria chamar Héstia")))
    r2 = cerbero.preparar_e_instalar_arma("qwen2.5-coder:3b", instalados_override=[], sincrono=False)
    assert r2["status"] == "cooldown_ssd"
    cerbero._COOLDOWN_PULL_FALHA.clear()


def test_cerbero_fila_retida_nao_marca_profundidade_como_critica_nem_delega(monkeypatch):
    from gateway import atlas, macmem
    q = ai_queue.AIQueue(start_worker=False)
    q._paused = True
    now = time.time()
    for i in range(15):
        t = ai_queue.Task(
            priority=2, seq=i, task_id=f"t_ret_{i}", app="falador", category="videos",
            title=f"v{i}", model="granite4.1:8b", kind="generate", payload={"prompt": "x"},
            status="queued", created_at=now - 600,
        )
        q._tasks[t.task_id] = t
        q._heap.append(t)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: q)
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": 6.0, "wired_gb": 3.0, "swap_gb": 1.0})

    mf = cerbero.metricas_fila_ia(agora=now)
    slo_prof = next(s for s in mf["slos"] if s["id"] == "fila_profundidade")
    assert slo_prof["ok"] is False
    assert slo_prof["severidade"] == "atencao"
    assert "retida/pausada" in slo_prof["detalhe"]

    cerbero.cuidar_das_metricas(agora=now)
    dels = [d for d in atlas.listar_delegacoes(origem="cerbero") if d["alvo"] == "cerbero:slo:fila_profundidade"]
    assert dels == []
