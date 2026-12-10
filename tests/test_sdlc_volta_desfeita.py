from gateway import sdlc_parte


def test_segunda_volta_avisa_que_a_tentativa_foi_desfeita(tmp_path):
    spec = "cab\n## Parte 1 — x\nfaça\n"
    p = sdlc_parte.montar(spec, 1, tmp_path, ["novo.py"], (), "=== novo.py ===\nX\n=== fim ===", "deu erro")
    assert "A TENTATIVA ANTERIOR FOI DESFEITA" in p and "nunca EDITAR" in p
    assert "DESFEITA" not in sdlc_parte.montar(spec, 1, tmp_path, ["novo.py"], (), "", "")
