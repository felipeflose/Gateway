from gateway.sdlc_laco import _prompt_coder


def test_prompt_do_coder_comeca_pela_skill():
    p = _prompt_coder("**O QUE:** x", {"a.py": ""}, "")
    assert p.startswith("# COMO VOCÊ TRABALHA NA ESTEIRA") and "# CARD" in p
    assert p.index("# CARD") < p.index("**O QUE:** x")
