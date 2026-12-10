from gateway import sdlc_laco


def test_arquivo_grande_nao_vai_inteiro_e_o_pequeno_vai():
    grande = "".join(f"linha_{i} = {i}\n" for i in range(400))
    p = sdlc_laco._prompt_coder("SPEC-AQUI", {"g.py": grande, "p.py": "Z = 1\n"}, "")
    assert "SPEC-AQUI" in p and "linha_399" not in p and "arquivo grande" in p and "g.py" in p
    assert "Z = 1" in p
