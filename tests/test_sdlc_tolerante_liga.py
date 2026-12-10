from gateway.sdlc_laco import _blocos

M = "=" * 3


def test_blocos_aceita_embalagem_errada():
    r = f"```python\n{M} EDITAR novo.py {M}\n```python\nX = 1\n```\n{M} fim {M}\n```"
    assert _blocos(r, {"novo.py": ""})["novo.py"] == "X = 1\n"
