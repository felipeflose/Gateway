import io, json, subprocess, sys

from gateway import db, sdlc_painel, sdlc_parte, sdlc_perfil


def test_pedir_junta_o_perfil_do_modelo(monkeypatch):
    sdlc_perfil.avisar("m:7b", "use o nome real do arquivo", "Parte 38")
    enviados = []

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def abrir(req, timeout=None):
        enviados.append(json.loads(req.data))
        return R(json.dumps({"response": "ok"}).encode())
    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", abrir)
    assert sdlc_parte.pedir("m:7b", "PEDIDO", 0.2) == "ok"
    assert enviados[0]["prompt"].startswith("PEDIDO") and "use o nome real do arquivo" in enviados[0]["prompt"]
    sdlc_parte.pedir("m:3b", "PEDIDO", 0.2)
    assert enviados[1]["prompt"] == "PEDIDO"


def test_registrar_guarda_o_estilo():
    assert sdlc_parte.registrar(5, {"ok": True}, 1, "## Parte 5\nFaça.\n")["estilo"] == "livre"
    assert sdlc_parte.registrar(5, {"ok": True}, 1)["estilo"] == "livre"
