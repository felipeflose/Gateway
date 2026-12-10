"""Ligações entre as tabelas (FOREIGN KEY), 02/12/2026. Felipe: "todas as tabelas se ligam, certo?" — não se ligavam:
o banco não tinha nenhuma FOREIGN KEY. Agora a lista db.FKS liga app, modelo, tarefa e sessão do Claude."""
import pytest

from gateway import ai_queue, audit, db, registry
from tests.conftest import manifest


def test_banco_recusa_registro_orfao():
    with pytest.raises(Exception, match="(?i)foreign key"):
        db.execute("INSERT INTO ai_tasks(task_id, app, model, created_at) VALUES('x', 'app-que-nao-existe', NULL, 0)")
    with pytest.raises(Exception, match="(?i)foreign key"):
        db.execute("INSERT INTO ai_task_io(task_id, payload) VALUES('tarefa-que-nao-existe', '{}')")


def test_gateway_e_admin_existem_como_sistema_e_nao_aparecem_como_app():
    nomes = {r["name"]: r["status"] for r in db.query("SELECT name, status FROM apps")}
    assert nomes.get("gateway") == "sistema" and nomes.get("admin") == "sistema"
    assert registry.get("gateway") is None and not registry.all_apps()
    with pytest.raises(registry.ManifestError):
        registry.register(manifest("gateway"))


def test_app_removida_guarda_o_historico_e_volta_na_mesma_linha():
    registry.register(manifest())
    q = ai_queue.AIQueue(ollama_url="http://ollama.test", start_worker=False)
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    registry.delete("demo")
    assert registry.get("demo") is None
    assert db.one("SELECT app FROM ai_tasks WHERE task_id=?", (t.task_id,))["app"] == "demo"   # histórico ligado
    assert db.one("SELECT status, token_hash FROM apps WHERE name='demo'") == {"status": "removida",
                                                                                "token_hash": None}
    _, token = registry.register(manifest())
    assert token and registry.get("demo")["status"] == "active"
    assert db.one("SELECT COUNT(*) n FROM modelos WHERE nome='qwen2.5:7b'")["n"] == 1


def test_auditoria_com_nome_que_nao_e_app_nao_se_perde():
    audit.record("core", "pedido_estranho", app="nao-sou-app", error="x")
    r = db.one("SELECT app, error FROM audit_events WHERE action='pedido_estranho'")
    assert r["app"] is None and "nao-sou-app" in r["error"]
