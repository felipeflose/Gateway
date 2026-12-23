"""23/12/2026: apagar modelo que já não está no SSD não é erro (qwen2.5vl:3b: 295 erros em 3 h no Tártaro)."""
import httpx

from gateway import tartaro
from tests.conftest import pais
from tests.test_ai_queue import FakeOllama, make_queue


class OllamaSemModelo(FakeOllama):
    def __call__(self, req):
        if req.url.path == "/api/delete":
            return httpx.Response(404, json={"error": "model not found"})
        return super().__call__(req)


def test_apagar_modelo_ausente_nao_e_erro():
    q = make_queue(OllamaSemModelo(), start=False)
    pais(modelos=["qwen2.5vl:3b"])
    assert q.delete_model("qwen2.5vl:3b") == (False, "não está no SSD")
    assert q.delete_model("qwen2.5vl:3b", forcar=True) == (False, "não está no SSD")
    assert tartaro.listar_erros(origem="ai") == []
