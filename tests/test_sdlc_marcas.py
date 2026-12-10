from gateway import sdlc_marcas as t

M = "=" * 3


def test_marcas_tortas_viram_certas():
    r = f"{M} EDITAR a.py {M}\n<<< \nX\n==== \nY\n>>> \n{M} fim {M}   \n"
    assert t.limpar(r) == f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n"


def test_resto_fica_igual():
    r = "  x = 1  \n<<<<\n    >>> a\nsem fim"
    assert t.limpar(r) == r
