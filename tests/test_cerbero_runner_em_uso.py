"""Regressão do Tártaro (família timeout/ai_queue, 20/12): o Cérbero não pode matar o runner do Ollama
enquanto há tarefa rodando — era isso que gerava "llama-server completion error: server is shutting down"."""
from __future__ import annotations

import time

from gateway import ai_queue, cerbero, macmem


def test_cerbero_nao_mata_runner_com_tarefa_rodando(monkeypatch):
    db_apps = "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)"
    from gateway import db
    db.execute(db_apps)
    db.garantir_modelo("qwen2.5-coder:7b")

    now = time.time()
    q = ai_queue.AIQueue(start_worker=False)
    t = ai_queue.Task(
        priority=4, seq=1, task_id="ai_gerando", app="admin", category="sdlc", title="programar",
        model="qwen2.5-coder:7b", kind="generate", payload={"prompt": "x"},
        status="running", created_at=now - 300, started_at=now - 60,
    )
    q._tasks[t.task_id] = t
    q._active = t
    q._heap = []
    q._last_progress = now - 300  # fila "parada" há 5 min (sem progresso global)

    monkeypatch.setattr(cerbero.ai_queue, "get_queue", lambda: q)
    # RAM crítica: sem a proteção, a Camada C caçaria o runner "órfão" e o mataria
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {
        "nivel": 4, "nome": "crítico", "total_gb": 16.0, "livre_gb": 0.9, "wired_gb": 8.0, "swap_gb": 5.2})

    ps_fake = ("PID ELAPSED RSS COMMAND\n"
               "7777 05:10 4194304 /opt/homebrew/bin/ollama runner --model /tmp/qwen2.5-coder-7b\n")
    mortos = []
    ac = cerbero.gerir_memoria_ram(ps_stdout=ps_fake, matar_fn=lambda pid, sig: mortos.append((pid, sig)))

    # O runner que serve a geração em curso NÃO é órfão: ninguém pode matá-lo
    assert mortos == []
    assert not any(a["tipo"] == "zumbi_processo" for a in ac)
    assert t.status == "running"


def test_cerbero_ainda_mata_runner_orfao_sem_tarefa(monkeypatch):
    """A autocura continua valendo quando não há tarefa ativa (caso do teste anti-2-modelos)."""
    from gateway import db
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) "
               "VALUES('admin', '{}', 'sistema', 0, 0)")

    q = ai_queue.AIQueue(start_worker=False)
    q._active = None
    q._heap = []
    q._last_progress = time.time() - 300

    monkeypatch.setattr(cerbero.ai_queue, "get_queue", lambda: q)
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {
        "nivel": 4, "nome": "crítico", "total_gb": 16.0, "livre_gb": 0.9, "wired_gb": 8.0, "swap_gb": 5.2})

    ps_fake = ("PID ELAPSED RSS COMMAND\n"
               "8888 05:10 4194304 /opt/homebrew/bin/ollama runner --model /tmp/x\n")
    mortos = []
    ac = cerbero.gerir_memoria_ram(ps_stdout=ps_fake, matar_fn=lambda pid, sig: mortos.append((pid, sig)))
    assert mortos == [(8888, 40405)] or mortos and mortos[0][0] == 8888
    assert any(a["tipo"] == "zumbi_processo" for a in ac)