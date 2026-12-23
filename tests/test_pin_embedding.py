"""23/12/2026: a faxina forçada apagava o nomic-embed-text mesmo com pin, e o Falador ficava sem embedding."""
from tests.conftest import pais
from tests.test_ai_queue import FakeOllama, make_queue


def _apagados(fake):
    return [c for c in fake.calls if c[0] == "/api/delete"]


def test_embedding_com_pin_sobrevive_a_faxina_forcada():
    fake = FakeOllama()
    q = make_queue(fake, start=False)
    pais(apps=["admin"], modelos=["nomic-embed-text:latest", "qwen2.5:7b"])
    q.pin("admin", "nomic-embed-text:latest", "falador")
    ok, why = q.delete_model("nomic-embed-text:latest", forcar=True)
    assert ok is False and why.startswith("pin de")
    assert _apagados(fake) == []


def test_resto_continua_igual():
    fake = FakeOllama()
    q = make_queue(fake, start=False)
    pais(apps=["admin"], modelos=["nomic-embed-text:latest", "qwen2.5:7b"])
    q.pin("admin", "qwen2.5:7b", "x")
    q.delete_model("qwen2.5:7b", forcar=True)                 # pin de LLM não segura a faxina
    q.delete_model("nomic-embed-text:latest", forcar=True)    # embedding sem pin também sai
    assert len(_apagados(fake)) == 2
