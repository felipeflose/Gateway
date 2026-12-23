"""Jano de ponta a ponta com repositórios de verdade; testes, servidor do QA e reinício são falsos."""
import subprocess

import pytest

from gateway import jano


def git(pasta, *args):
    return subprocess.run(["git", *args], cwd=pasta, capture_output=True, text=True, check=True).stdout.strip()


def escrever(pasta, nome, msg):
    (pasta / nome).parent.mkdir(exist_ok=True)
    (pasta / nome).write_text(msg)
    git(pasta, "add", nome)
    git(pasta, "commit", "-qm", msg)


@pytest.fixture
def mundo(tmp_path, monkeypatch):
    for k in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{k}_NAME", "t")
        monkeypatch.setenv(f"GIT_{k}_EMAIL", "t@t")
    prod, qa = tmp_path / "prod", tmp_path / "qa"
    prod.mkdir()
    git(prod, "init", "-q", "-b", "main")
    escrever(prod, ".gitignore", "data/\n")
    git(prod, "branch", "card")
    git(prod, "worktree", "add", "-q", "-b", "qa", str(qa), "main")
    git(prod, "switch", "-q", "card")
    escrever(prod, "novo.txt", "card")
    git(prod, "switch", "-q", "main")
    estado = {"falhas": [set(), set()], "fumaca": [], "reinicio": [0, 0], "reinicios": 0}
    monkeypatch.setattr(jano, "PROD", prod)
    monkeypatch.setattr(jano, "QA", qa)
    monkeypatch.setattr(jano, "testes", lambda *a, **k: estado["falhas"].pop(0) if estado["falhas"] else {"t::x"})
    monkeypatch.setattr(jano, "fumaca_qa", lambda: estado["fumaca"])

    def reiniciar():
        estado["reinicios"] += 1
        return estado["reinicio"].pop(0)

    monkeypatch.setattr(jano, "reiniciar_prod", reiniciar)
    return prod, qa, estado


def test_passou_vai_para_a_prod(mundo):
    prod, qa, estado = mundo
    r = jano.entregar("card")
    assert r["status"] == "promovido" and (prod / "novo.txt").exists()
    assert git(prod, "rev-parse", "HEAD") == r["sha"] and estado["reinicios"] == 1


def test_teste_novo_falhando_nao_toca_na_prod(mundo):
    prod, qa, estado = mundo
    estado["falhas"] = [set(), {"t::x"}, {"t::x"}]
    antes = git(prod, "rev-parse", "HEAD")
    r = jano.entregar("card")
    assert r["status"] == "reprovado_qa" and git(prod, "rev-parse", "HEAD") == antes and estado["reinicios"] == 0
    assert git(qa, "rev-parse", "HEAD") == antes      # o qa volta para a main


def test_qa_doente_nao_toca_na_prod(mundo):
    prod, _, estado = mundo
    estado["fumaca"] = ["/health 500"]
    r = jano.entregar("card")
    assert r["status"] == "reprovado_qa" and not (prod / "novo.txt").exists()


def test_prod_doente_volta_a_versao_anterior(mundo):
    prod, _, estado = mundo
    estado["reinicio"] = [2, 0]
    antes = git(prod, "rev-parse", "HEAD")
    r = jano.entregar("card")
    assert r["status"] == "revertido" and git(prod, "rev-parse", "HEAD") == antes and estado["reinicios"] == 2


def test_mudanca_no_proprio_jano_espera_o_dono(mundo):
    prod, _, _ = mundo
    git(prod, "switch", "-q", "card")
    escrever(prod, "gateway/jano.py", "eu")
    git(prod, "switch", "-q", "main")
    assert jano.entregar("card")["status"] == "precisa_do_felipe"


def test_fila_nao_repete_o_ramo(mundo):
    assert jano.pedir("esteira/KAN-1", "KAN-1") == jano.pedir("esteira/KAN-1", "KAN-1")
    assert len(list((jano._pasta() / "fila").glob("*.json"))) == 1


def test_prod_doente_com_commit_por_cima_reverte_so_o_candidato(mundo, monkeypatch):
    prod, _, estado = mundo

    def reiniciar():
        estado["reinicios"] += 1
        if estado["reinicios"] == 1:
            escrever(prod, "de_outro.txt", "outro")     # alguém commita durante o reinício
            return 2
        return 0

    monkeypatch.setattr(jano, "reiniciar_prod", reiniciar)
    r = jano.entregar("card")
    assert r["status"] == "revertido"
    assert not (prod / "novo.txt").exists() and (prod / "de_outro.txt").exists()
