import subprocess
from gateway.sdlc import diff


def _repo(tmp_path):
    g = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    (tmp_path / "calc.py").write_text("x = 1\n"); g("add", "-A"); g("commit", "-qm", "i")
    return g


def test_diff_nao_leva_pycache(tmp_path):
    g = _repo(tmp_path)
    (tmp_path / "calc.py").write_text("x = 2\n")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "calc.cpython-314.pyc").write_bytes(b"\x00lixo")
    (tmp_path / "solto.pyc").write_bytes(b"\x00")
    d = diff(tmp_path)
    assert "calc.py" in d and "x = 2" in d
    assert "__pycache__" not in d and ".pyc" not in d
    staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=tmp_path, capture_output=True, text=True).stdout
    assert staged.split() == ["calc.py"]


def test_arquivo_novo_continua_indo(tmp_path):
    _repo(tmp_path)
    (tmp_path / "novo.py").write_text("y = 1\n")
    assert "novo.py" in diff(tmp_path)
