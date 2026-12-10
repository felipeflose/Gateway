from gateway import sdlc_laco

M = "=" * 3


def _ed(antigo, novo):
    return f"{M} EDITAR a.py {M}\n<<<<\n{antigo}\n====\n{novo}\n>>>>\n{M} fim {M}\n"


def test_tres_editar_no_mesmo_arquivo_valem_todos():
    atuais = {"a.py": "A = 1\nB = 1\nC = 1\n"}
    r = sdlc_laco._blocos(_ed("A = 1", "A = 2") + _ed("B = 1", "B = 2") + _ed("C = 1", "C = 2"), atuais)
    assert r["a.py"] == "A = 2\nB = 2\nC = 2\n"


def test_editar_pode_usar_o_que_o_anterior_escreveu():
    r = sdlc_laco._blocos(_ed("A = 1", "A = 2") + _ed("A = 2", "A = 3"), {"a.py": "A = 1\n"})
    assert r["a.py"] == "A = 3\n"
