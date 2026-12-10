from gateway import sdlc_laco


def test_revisor_de_outra_familia_e_maior():
    coder, revisor = sdlc_laco._modelos()
    assert revisor == "qwen2.5-coder:14b" and coder != revisor


def test_prompt_do_revisor_diz_que_o_aceite_passou_e_exige_citar_a_spec():
    p = sdlc_laco._prompt_revisor("faça X", "+X")
    assert "JÁ PASSOU" in p and "APROVADO" in p and "Nunca reprove" in p     # Parte 35
