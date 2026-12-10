from gateway import sdlc_blocos

M = "=" * 3


def _bloco(caminho, conteudo):
    return f"{M} {caminho} {M}\n{conteudo}{M} fim {M}"


def test_blocos_inteiro_editar_e_tolerante():
    atuais = {"m.py": "a = 1\nb = 2\n"}
    editar = f"{M} EDITAR m.py {M}\n<<<<\nb = 2\n====\nb = 3\n>>>>\n{M} fim {M}"
    assert sdlc_blocos._blocos(editar, atuais) == {"m.py": "a = 1\nb = 3\n"}
    assert sdlc_blocos._blocos(_bloco("n.py", "x = 1\n"), atuais) == {"n.py": "x = 1\n"}
    assert sdlc_blocos._blocos(_bloco("n.py", "```python\nx = 1\n```\n"), atuais) == {"n.py": "x = 1\n"}
    duas = editar + "\n" + f"{M} EDITAR m.py {M}\n<<<<\na = 1\n====\na = 0\n>>>>\n{M} fim {M}"
    assert sdlc_blocos._blocos(duas, atuais) == {"m.py": "a = 0\nb = 3\n"}       # as duas edições valem
    junto = editar + "\n" + _bloco("n.py", "x = 1\n")                 # edição seguida de arquivo inteiro
    assert sdlc_blocos._blocos(junto, atuais) == {"m.py": "a = 1\nb = 3\n", "n.py": "x = 1\n"}
    assert sdlc_blocos._blocos("### m.py\n```python\nx = 1\n```\n", atuais) == {"m.py": "x = 1\n"}
    assert sdlc_blocos._blocos("veja execucoes}\n```js\nx\n```\n", atuais) == {}     # caminho desconhecido: ignora
