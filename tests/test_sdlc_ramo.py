import subprocess

import pytest

from gateway import sdlc


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


def test_ramo_da_esteira_nao_bate_com_ramo_sdlc_de_outra_sessao(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    subprocess.run(["git", "-C", str(r), "worktree", "add", "-B", "sdlc/KAN-1", str(tmp_path / "outra")],
                   check=True, capture_output=True)
    w = sdlc.preparar(r, "KAN-1")
    ramo = subprocess.run(["git", "-C", str(w), "branch", "--show-current"], capture_output=True, text=True).stdout
    assert ramo.strip() == "esteira/KAN-1"
    sdlc.limpar(r, "KAN-1")
    ramos = subprocess.run(["git", "-C", str(r), "branch", "--list", "esteira/*"], capture_output=True, text=True).stdout
    assert ramos.strip() == ""


def test_app_sem_git(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    (tmp_path / "semgit").mkdir()
    with pytest.raises(sdlc.SdlcErro):
        sdlc.preparar(tmp_path / "semgit", "KAN-2")
