import pytest

from gateway import jano, jano_ramo


def test_jano_abre_o_ramo_da_main_e_fecha_sem_perder_trabalho(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    g = lambda *a: jano._git(repo, "-c", "user.name=t", "-c", "user.email=t@t", *a)  # noqa: E731
    g("init", "-q", "-b", "main")
    (repo / "a.py").write_text("1\n")
    g("add", "-A"), g("commit", "-qm", "a")
    monkeypatch.setattr(jano, "PROD", repo)
    monkeypatch.setattr(jano_ramo, "OBRA", tmp_path / "obra")
    pasta = jano_ramo.abrir("atlas/abc-1")
    assert (pasta / "a.py").read_text() == "1\n" and jano_ramo.abrir("atlas/abc-1") == pasta
    (pasta / "a.py").write_text("2\n")
    assert jano_ramo.fechar("atlas/abc-1") is False and pasta.is_dir()      # nada se perde
    jano._git(pasta, "checkout", "-q", "a.py")
    assert jano_ramo.fechar("atlas/abc-1") is True and not pasta.exists()
    for ruim in ("main", "qa", "../x", "atlas/..", "-b/x y"):
        with pytest.raises(ValueError):
            jano_ramo.abrir(ruim)
