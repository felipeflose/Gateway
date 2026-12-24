"""O vigia só registra queda (erro) quando ninguém mandou parar: o Talos desligando apps não é falha."""
import pytest

from gateway import db, main, whatsapp


@pytest.mark.parametrize("mandada,acao,status,avisos", [(True, "app_stopped", "ok", 0), (False, "app_down", "error", 1)])
def test_parada_mandada_nao_e_queda(monkeypatch, mandada, acao, status, avisos):
    enviados = []
    monkeypatch.setattr(whatsapp, "notify_admin", lambda *a, **k: enviados.append(a))
    db.kv_set("intent_stop:x", True if mandada else None)
    main._app_parou("x")
    linha = db.one("SELECT action, status FROM audit_events WHERE module='procs' ORDER BY ts DESC LIMIT 1")
    assert (linha["action"], linha["status"], len(enviados)) == (acao, status, avisos)
