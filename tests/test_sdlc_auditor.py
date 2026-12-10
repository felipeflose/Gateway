from gateway import sdlc_parte

M = "=" * 3
SPEC = "Decisões\n---\n## Parte 97 — b\nX deve ser 3\n---\n## Parte 98 — c\n"


def test_entrega_aprovada_volta_com_a_auditoria_do_modelo_auditor(tmp_path):
    (tmp_path / "t.py").write_text("import m\ndef test_m():\n    assert m.X == 3\n")
    vistos = []

    def pedir(modelo, prompt, temperatura):
        vistos.append((modelo, prompt))
        if modelo == sdlc_parte.AUDITOR:
            return "OK"
        return f"{M} m.py {M}\nX = 3\n{M} fim {M}"

    r = sdlc_parte.rodar(SPEC, 97, tmp_path, ["c"], 1, ["t.py"], ["m.py"], pedir=pedir)
    assert r["ok"] is True and r["auditoria"] == "OK"
    assert sdlc_parte.AUDITOR == "qwen2.5-coder:14b"
    prompt_auditor = vistos[-1][1]
    assert "X deve ser 3" in prompt_auditor and "+X = 3" in prompt_auditor and "Parte 98" not in prompt_auditor


def test_auditor_que_falha_nao_derruba_a_entrega(tmp_path):
    (tmp_path / "t.py").write_text("import m\ndef test_m():\n    assert m.X == 3\n")

    def pedir(modelo, prompt, temperatura):
        if modelo == sdlc_parte.AUDITOR:
            raise RuntimeError("fila cheia")
        return f"{M} m.py {M}\nX = 3\n{M} fim {M}"

    r = sdlc_parte.rodar(SPEC, 97, tmp_path, ["c"], 1, ["t.py"], ["m.py"], pedir=pedir)
    assert r["ok"] is True and r["auditoria"].startswith("auditoria falhou")
