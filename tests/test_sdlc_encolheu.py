from gateway import sdlc_parte

M = "=" * 3
SPEC = "Decisões\n---\n## Parte 97 — b\nmude A\n---\n"


def test_grande_reescrito_pela_metade_e_recusado_e_volta_ao_original(tmp_path):
    grande = "".join(f"L{i} = {i}\n" for i in range(200))
    (tmp_path / "g.py").write_text(grande)
    (tmp_path / "t.py").write_text("def test_ok():\n    assert True\n")
    r = sdlc_parte.rodar(SPEC, 97, tmp_path, ["c"], 1, ["t.py"], ["g.py"], grandes=["g.py"],
                         pedir=lambda m, p, t: f"{M} g.py {M}\nA = 1\n{M} fim {M}")
    assert r["ok"] is False and "reescrito pela metade" in r["erro"]
    assert (tmp_path / "g.py").read_text() == grande
