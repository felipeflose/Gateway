"""A faxina de reinício da fila ("tarefa interna órfã limpa") é limpeza de rotina, não erro do Tártaro.

A família gateway_reinicio (origem ai_queue) era inflada por tarefas internas (atlas/sdlc/...) que a fila
descarta de propósito ao ligar (_retomar_do_banco). Cada reinício contava como falha no Tártaro.
"""
from gateway import ai_queue, db, tartaro


def test_orfa_limpa_no_reinicio_classifica_como_ignorar():
    cat, sev, mot = tartaro.classificar_erro("Gateway reiniciado: tarefa interna órfã limpa", "ai_queue", "sdlc:programar")
    assert cat == "gateway_reinicio" and sev == "ignorar" and "limpeza de rotina" in mot


def test_registrar_erro_de_orfa_limpa_nao_vira_linha_no_tartaro():
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    db.garantir_modelo("qwen2.5-coder:7b")
    r = tartaro.registrar_erro(origem="ai_queue", agente="sdlc", app="admin", modelo="qwen2.5-coder:7b",
                               acao_origem="sdlc:programar",
                               erro_bruto="Gateway reiniciado: tarefa interna órfã limpa", capturar_infra=False)
    assert r.get("ignorado") is True
    assert db.one("SELECT COUNT(*) AS n FROM tartaro_erros")["n"] == 0


def test_falha_de_reinicio_real_continua_contando():
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    db.garantir_modelo("qwen2.5-coder:7b")
    r = tartaro.registrar_erro(origem="ai_queue", agente="sdlc", app="admin", modelo="qwen2.5-coder:7b",
                               acao_origem="sdlc:programar",
                               erro_bruto="Gateway reiniciado: tarefa sem pedido gravado", capturar_infra=False)
    assert r.get("ignorado") is None
    assert r["categoria_erro"] == "gateway_reinicio"
    assert db.one("SELECT COUNT(*) AS n FROM tartaro_erros")["n"] == 1


def test_retomar_do_banco_descarta_orfa_sem_registrar_erro_no_tartaro():
    db.execute("INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES('admin', '{}', 'sistema', 0, 0)")
    db.garantir_modelo("qwen2.5-coder:14b")
    db.execute(
        "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at) "
        "VALUES('t_orfa', 'admin', 'sdlc', 'x', 'qwen2.5-coder:14b', 'generate', 0, 'queued', ?)",
        (0.0,),
    )
    db.execute("INSERT INTO ai_task_io(task_id, payload, meta, auto_lifecycle) VALUES('t_orfa', '{\"prompt\":\"a\"}', '{}', 0)")
    ai_queue.AIQueue(start_worker=False)
    assert db.one("SELECT status FROM ai_tasks WHERE task_id='t_orfa'")["status"] == "cancelled"
    assert db.one("SELECT COUNT(*) AS n FROM tartaro_erros")["n"] == 0
