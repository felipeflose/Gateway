from gateway import sdlc_parte

M = "=" * 3
SPEC = "Decisões\n## Parte 1 — a\nx\n---\n## Parte 97 — b\nfaça m.py --- sem cortar aqui\nfim da 97\n---\n## Parte 98 — c\n"


def test_montar_pega_decisoes_e_so_a_parte_pedida(tmp_path):
    p = sdlc_parte.montar(SPEC, 97, tmp_path, ["m.py"], [], "", "")
    assert "Decisões" in p and "fim da 97" in p and "=== fim ===" in p and "m.py" in p.split("Arquivos que você pode escrever")[-1] and "Parte 98" not in p and "(arquivo novo)" in p


def test_rodar_sobe_a_escada_e_escreve_so_no_worktree(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_m.py").write_text("import m\ndef test_m():\n    assert m.X == 3\n")
    pedidos = []

    def pedir(modelo, prompt, temperatura):
        pedidos.append(modelo)
        valor = 3 if modelo == "grande" else 2
        return f"{M} m.py {M}\nX = {valor}\n{M} fim {M}"

    r = sdlc_parte.rodar(SPEC, 97, tmp_path, ["pequeno", "grande"], 2, ["tests/test_m.py"], ["m.py"], pedir=pedir)
    assert (r["ok"], r["modelo"], r["volta"]) == (True, "grande", 1) and "auditoria" in r
    assert pedidos[:3] == ["pequeno", "pequeno", "grande"]
    assert (tmp_path / "m.py").read_text() == "X = 3\n"


def test_rodar_parte_do_original_em_cada_volta(tmp_path):
    (tmp_path / "g.py").write_text("A = 1\n")
    (tmp_path / "t.py").write_text("import g\ndef test_g():\n    assert g.A == 9\n")
    edit = f"{M} EDITAR g.py {M}\n<<<<\nA = 1\n====\nA = 1\nB = 2\n>>>>\n{M} fim {M}"
    sdlc_parte.rodar(SPEC, 97, tmp_path, ["x"], 3, ["t.py"], ["g.py"], pedir=lambda m, p, t: edit)
    assert (tmp_path / "g.py").read_text() == "A = 1\n"          # falhou: voltou ao original


def test_pedir_manda_json_e_nao_engole_erro(monkeypatch):
    import io, json as _json
    visto = {}

    def urlopen(req, timeout=0):
        visto["tipo"] = req.get_header("Content-type")
        return io.BytesIO(_json.dumps({"response": "oi"}).encode())

    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", urlopen)
    assert sdlc_parte.pedir("m", "p", 0.2) == "oi" and visto["tipo"] == "application/json"

    def quebra(req, timeout=0):
        raise OSError("caiu")

    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", quebra)
    assert "caiu" in sdlc_parte.pedir("m", "p", 0.2)


def test_principal_le_o_arquivo_da_spec(tmp_path):
    (tmp_path / "s.md").write_text(SPEC)
    visto = {}

    def rodar(spec_txt, n, worktree, modelos, voltas, testes, arquivos, grandes=(), pedir=None):
        visto.update(spec=spec_txt, n=n, modelos=modelos, grandes=list(grandes))
        return {"ok": True}

    argv = [str(tmp_path / "s.md"), "97", str(tmp_path), "--modelos", "a", "b", "--voltas", "2",
            "--testes", "t.py", "--arquivos", "m.py", "--grandes", "g.py"]
    assert sdlc_parte.principal(argv, rodar=rodar) == {"ok": True}
    assert visto == {"spec": SPEC, "n": 97, "modelos": ["a", "b"], "grandes": ["g.py"]}
