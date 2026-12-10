import subprocess

from gateway import sdlc, sdlc_laco, sdlc_parte

M = "=" * 3


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\nY = 1\n")
    (r / "docs/specs").mkdir(parents=True); (r / "docs/specs/KAN-9.md").write_text("X deve ser 3 e Y deve ser 5")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


CARD = {"key": "KAN-9", "app": "demo", "spec": "docs/specs/KAN-9.md",
        "aceite": "python3 -c 'import a; assert a.X == 3'", "arquivos": ["a.py"]}
CODER = f"{M} a.py {M}\nX = 3\nY = 1\n{M} fim {M}"


def _ed(antigo, novo):
    return f"{M} EDITAR a.py {M}\n<<<<\n{antigo}\n====\n{novo}\n>>>>\n{M} fim {M}\n"


def _rodar(tmp_path, monkeypatch, resposta_tl):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    vistos = []

    def perguntar(modelo, prompt, **k):
        vistos.append((modelo, prompt))
        return resposta_tl if modelo == "qwen2.5-coder:14b" else CODER

    res = sdlc_laco.executar(CARD, r, perguntar)
    return res, vistos, sdlc.preparar(r, "KAN-9")


def test_tech_lead_arruma_e_o_ajuste_fica(tmp_path, monkeypatch):
    res, vistos, w = _rodar(tmp_path, monkeypatch, _ed("Y = 1", "Y = 5"))
    assert res["status"] == "aprovado" and res["motivo"] == "tech lead ajustou"
    assert (w / "a.py").read_text() == "X = 3\nY = 5\n" and "+Y = 5" in res["diff"]
    modelo, prompt = vistos[-1]
    assert modelo == "qwen2.5-coder:14b" and "tech lead" in prompt and "=== a.py ===\nX = 3\nY = 1\n" in prompt


def test_ajuste_que_quebra_o_teste_volta_a_entrega_do_coder(tmp_path, monkeypatch):
    res, _, w = _rodar(tmp_path, monkeypatch, _ed("X = 3", "X = 9"))
    assert res["status"] == "aprovado" and res["motivo"].startswith("ajuste do tech lead não passou")
    assert (w / "a.py").read_text() == "X = 3\nY = 1\n"


def test_tech_lead_aprova(tmp_path, monkeypatch):
    res, _, _ = _rodar(tmp_path, monkeypatch, "APROVADO")
    assert {k: res[k] for k in ("status", "voltas", "motivo")} == {"status": "aprovado", "voltas": 1, "motivo": ""}


def test_auditor_da_ferramenta_e_o_14b():
    assert sdlc_parte.AUDITOR == "qwen2.5-coder:14b"
