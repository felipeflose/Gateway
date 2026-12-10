import pytest
from gateway.sdlc_laco import _blocos
from gateway.sdlc import SdlcErro

G = "".join(f"linha {i}\n" for i in range(400))


def test_blocos_recusa_reescrever_arquivo_grande():
    with pytest.raises(SdlcErro, match="arquivo grande"):
        _blocos("=== g.html ===\nsó isto\n=== fim ===\n", {"g.html": G})


def test_blocos_editar_em_arquivo_grande_continua_valendo():
    r = _blocos("=== EDITAR g.html ===\n<<<<\nlinha 5\n====\nlinha cinco\n>>>>\n=== fim ===", {"g.html": G})
    assert r["g.html"].count("\n") == 400 and "linha cinco\n" in r["g.html"]
