"""O Zeus também usa o Claude Haiku pela pista expressa (Felipe, 22/12/2026)."""
import pytest

from gateway import ai_queue, claude_fila

ADMIN = {"name": "admin", "admin": True, "manifest": {}}


@pytest.fixture
def fila(monkeypatch):
    monkeypatch.setattr(claude_fila, "executar", lambda kind, model, payload: {"response": "ok", "model": model})
    return ai_queue.AIQueue()


@pytest.mark.parametrize("quem", ["odisseu", "zeus"])
def test_quem_pode(fila, quem):
    t = fila.submit(ADMIN, kind="generate", model="claude/haiku", payload={"prompt": "x"}, caller=quem)
    assert t.future.result(timeout=10)["response"] == "ok" and t.category == quem


@pytest.mark.parametrize("quem", ["atlas", "prometeu", None])
def test_os_outros_seguem_barrados(fila, quem):
    with pytest.raises(ai_queue.QueueDenied):
        fila.submit(ADMIN, kind="generate", model="claude/haiku", payload={"prompt": "x"}, caller=quem)


def test_lista_exata():
    assert claude_fila.QUEM == ("odisseu", "zeus", "angelia")   # Angelia: N2 no claude-code (Felipe, 24/12/2026)
