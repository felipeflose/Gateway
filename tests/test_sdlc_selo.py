from gateway import sdlc_selo

M = "=" * 3


def test_copiado():
    assert sdlc_selo.copiado(f"## Parte 9\n```\n{M} EDITAR a.py {M}\n<<<<\nx\n====\ny\n>>>>\n{M} fim {M}\n```\n") is True
    assert sdlc_selo.copiado(f"## Parte 9\n{M} gateway/x.py {M}\nX\n{M} fim {M}\n") is True
    assert sdlc_selo.copiado(f"## Parte 9\nFaça a soma. No fim escreva {M} fim {M}.\n{M} fim {M}\n") is False
    assert sdlc_selo.copiado("## Parte 9\nFaça a função soma.\n") is False
    assert sdlc_selo.copiado("") is False and sdlc_selo.copiado(None) is False


def test_porque_fim():
    assert sdlc_selo.porque_fim(True) == "passou nos testes da spec"
    assert sdlc_selo.porque_fim(False) == "falhou em todas as voltas; o log está no resultado"
