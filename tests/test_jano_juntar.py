import subprocess

import pytest

from gateway.jano import juntar_no_qa


def git(pasta, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=pasta,
                          capture_output=True, text=True, check=True).stdout.strip()


def escrever(pasta, nome, texto, msg):
    (pasta / nome).write_text(texto)
    git(pasta, "add", nome)
    git(pasta, "commit", "-qm", msg)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for k, v in {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                 "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}.items():
        monkeypatch.setenv(k, v)
    git(tmp_path, "init", "-q", "-b", "main")
    escrever(tmp_path, "a.txt", "um\n", "base")
    git(tmp_path, "switch", "-qc", "card")
    escrever(tmp_path, "b.txt", "card\n", "card")
    git(tmp_path, "switch", "-qc", "qa", "main")
    return tmp_path


def test_junta(repo):
    r = juntar_no_qa(repo, "card")
    assert r == {"status": "juntou", "sha": git(repo, "rev-parse", "HEAD")}
    assert (repo / "b.txt").read_text() == "card\n"
    assert git(repo, "rev-parse", "main") != r["sha"]


def test_conflito_deixa_o_qa_como_estava(repo):
    escrever(repo, "b.txt", "outro\n", "no qa")
    antes = git(repo, "rev-parse", "HEAD")
    assert juntar_no_qa(repo, "card") == {"status": "conflito", "sha": antes}
    assert git(repo, "status", "--porcelain") == ""


def test_pasta_suja_nao_junta(repo):
    (repo / "a.txt").write_text("mexido\n")
    antes = git(repo, "rev-parse", "HEAD")
    assert juntar_no_qa(repo, "card") == {"status": "sujo", "sha": antes}


def test_nunca_junta_fora_do_qa(repo):
    git(repo, "switch", "-q", "main")
    antes = git(repo, "rev-parse", "HEAD")
    assert juntar_no_qa(repo, "card") == {"status": "fora_do_qa", "sha": antes}
    assert git(repo, "rev-parse", "HEAD") == antes


def test_ramo_que_nao_existe(repo):
    antes = git(repo, "rev-parse", "HEAD")
    assert juntar_no_qa(repo, "nada") == {"status": "sem_ramo", "sha": antes}
