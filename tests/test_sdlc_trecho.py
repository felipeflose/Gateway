from gateway import sdlc_trecho as t

M = "=" * 3


def test_achar_exato_e_sem_espacos():
    base = "a\n  <div>x</div>\nb\n"
    assert t.achar(base, "  <div>x</div>") == (2, 17)
    assert t.achar(base, "<div>x</div>") == (2, 17)
    assert t.achar(base, "<div>x</div>  \nb") == (2, 19)
    assert t.achar(base, "nada") is None and t.achar(base, "") is None and t.achar(base, "  ") is None


def test_consertar_editar_com_setas_no_lugar_do_igual():
    r = f"{M} EDITAR a.py {M}\n<<<<\nX\n>>>> \nY\n{M} fim {M}\n"
    assert t.consertar(r) == f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n"


def test_consertar_nao_mexe_no_que_esta_certo():
    r = f"{M} EDITAR a.py {M}\n<<<<\nX\n====\nY\n>>>>\n{M} fim {M}\n{M} b.py {M}\n>>>>\n{M} fim {M}\n"
    assert t.consertar(r) == r
