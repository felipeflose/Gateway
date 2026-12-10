import pytest
from gateway import sdlc_grande
from gateway.sdlc import SdlcErro

G = "".join(f"linha {i}\n" for i in range(400))


def test_arquivo_pequeno_e_novo_passam():
    assert sdlc_grande.conferir({"a.py": "y\n"}, {"a.py": "x\n"}) == {"a.py": "y\n"}
    assert sdlc_grande.conferir({"n.py": "x\n"}, {}) == {"n.py": "x\n"}
    assert sdlc_grande.conferir({"n.py": "x\n"}, {"n.py": ""}) == {"n.py": "x\n"}


def test_grande_editado_ou_maior_passa():
    novo = G.replace("linha 5\n", "linha cinco\n")
    assert sdlc_grande.conferir({"g.html": novo}, {"g.html": G}) == {"g.html": novo}
    assert sdlc_grande.conferir({"g.html": G + "mais\n"}, {"g.html": G}) == {"g.html": G + "mais\n"}


def test_grande_reescrito_curto_e_recusado():
    with pytest.raises(SdlcErro, match="arquivo grande g.html"):
        sdlc_grande.conferir({"g.html": "só isto\n"}, {"g.html": G})
    with pytest.raises(SdlcErro, match="EDITAR"):
        sdlc_grande.conferir({"g.html": "".join(f"l{i}\n" for i in range(199))}, {"g.html": G})


def test_limite():
    trezentas = "l\n" * 300
    assert sdlc_grande.conferir({"b": "x\n"}, {"b": trezentas}) == {"b": "x\n"}        # 300 linhas ainda não é grande
    assert sdlc_grande.conferir({"g.html": "".join(f"l{i}\n" for i in range(200))}, {"g.html": G})   # metade exata passa
