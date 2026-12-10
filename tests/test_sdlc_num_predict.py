import io, json

from gateway import sdlc_parte


def _enviado(monkeypatch, prompt):
    enviados = []

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def abrir(req, timeout=None):
        enviados.append(json.loads(req.data))
        return R(json.dumps({"response": "ok"}).encode())
    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", abrir)
    sdlc_parte.pedir("m", prompt, 0.2)
    return enviados[0]["options"]["num_predict"]


def test_resposta_cabe_um_arquivo_inteiro(monkeypatch):
    assert _enviado(monkeypatch, "P") == 4096


def test_pedido_grande_encolhe_a_resposta_para_caber_em_8192(monkeypatch):
    n = _enviado(monkeypatch, "x" * 12000)
    assert n == 8192 - 400 - int(12000 / 2.7) and n + int(12000 / 2.7) + 256 <= 8192
    assert _enviado(monkeypatch, "x" * 40000) == 1500
