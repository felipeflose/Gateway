from gateway import sdlc_parte

SPEC = "Decisões\n---\n## Parte 97 — b\nX deve ser 3\n### Teste\nTESTE-SECRETO\n---\n"


def test_auditor_nao_ve_o_teste_e_sabe_que_a_parte_e_o_pedido(tmp_path):
    (tmp_path / "m.py").write_text("X = 3\n")
    vistos = []
    sdlc_parte.auditar(SPEC, 97, tmp_path, {"m.py": "X = 1\n"}, pedir=lambda m, p, t: vistos.append(p) or "OK")
    assert "X deve ser 3" in vistos[0] and "TESTE-SECRETO" not in vistos[0] and "É o pedido" in vistos[0]
