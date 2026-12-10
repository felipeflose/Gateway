from gateway import sdlc_fechar as t

M = "=" * 3


def test_fecha_editar_sem_setas():
    r = f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n{M} fim {M}\n"
    assert t.fechar(r) == f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n"


def test_bloco_certo_e_arquivo_inteiro_ficam_iguais():
    r = f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n{M} b.py {M}\n====\n{M} fim {M}"
    assert t.fechar(r) == r
