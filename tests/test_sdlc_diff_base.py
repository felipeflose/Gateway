import subprocess
from gateway import sdlc


def _git(r, *a):
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)


def test_diff_so_mostra_a_mudanca_do_card_mesmo_em_ramo_a_frente_do_main(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n"); _git(r, "add", "."); _git(r, "commit", "-m", "i")
    _git(r, "checkout", "-b", "feat")
    (r / "b.py").write_text("Y = 1\n"); _git(r, "add", "."); _git(r, "commit", "-m", "feat")
    w = sdlc.preparar(r, "KAN-8")
    sdlc.escrever(w, ["a.py"], {"a.py": "X = 2\n"})
    d = sdlc.diff(w)
    assert "+X = 2" in d and "b.py" not in d
    sdlc.limpar(r, "KAN-8")
