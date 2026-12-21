import subprocess, pytest
from gateway import sdlc

def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r

def test_worktree_isola_testa_e_limpa(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    w = sdlc.preparar(r, "KAN-9")
    sdlc.escrever(w, ["a.py"], {"a.py": "X = 2\n"})
    assert (r / "a.py").read_text() == "X = 1\n"                  # a pasta de verdade não muda
    assert "+X = 2" in sdlc.diff(w)
    assert sdlc.testar(w, "python3 -c 'import a; assert a.X == 2'")["ok"] is True
    with pytest.raises(sdlc.SdlcErro):
        sdlc.escrever(w, ["a.py"], {"../fora.py": "x"})
    sdlc.limpar(r, "KAN-9")
    assert not w.exists()


def test_worktree_prune_faz_retry_com_backoff(tmp_path, monkeypatch):
    chamadas = []

    def fake_run(cmd, **kw):
        chamadas.append((cmd, kw.get("timeout")))
        if len(chamadas) == 1:
            raise subprocess.TimeoutExpired(cmd, kw.get("timeout") or 90)
        if len(chamadas) == 2:
            return subprocess.CompletedProcess(cmd, 1, "", "lock")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(sdlc.subprocess, "run", fake_run)
    monkeypatch.setattr(sdlc.time, "sleep", lambda s: None)
    assert sdlc._worktree_prune(tmp_path, timeout=90, tentativas=3, backoff_s=0.1) is True
    assert len(chamadas) == 3
    assert all(to == 90 for _, to in chamadas)
