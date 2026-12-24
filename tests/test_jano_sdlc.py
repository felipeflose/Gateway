"""A esteira (~/sdlc) vai pelo mesmo caminho do Gateway: ramo → sdlc-qa → main."""
import pytest

from gateway import jano, jano_ramo
from .test_jano_entregar import escrever, git, mundo  # noqa: F401


@pytest.fixture
def esteira(mundo, tmp_path):  # noqa: F811
    prod, qa, estado = mundo
    sdlc, sdlc_qa = tmp_path / "sdlc", tmp_path / "sdlc-qa"
    sdlc.mkdir()
    git(sdlc, "init", "-q", "-b", "main")
    escrever(sdlc, "base.py", "base")
    git(sdlc, "worktree", "add", "-q", "-b", "qa", str(sdlc_qa), "main")
    git(sdlc, "switch", "-q", "-c", "card")
    escrever(sdlc, "novo.py", "card")
    git(sdlc, "switch", "-q", "main")
    estado["falhas"] = [set(), set(), set(), set()]
    return prod, sdlc, sdlc_qa, estado


def test_ramo_da_esteira_passa_no_qa_e_entra_na_main_dela(esteira):
    prod, sdlc, _, estado = esteira
    antes = git(prod, "rev-parse", "HEAD")
    r = jano.entregar("sdlc:card")
    assert r["status"] == "promovido" and (sdlc / "novo.py").exists() and estado["reinicios"] == 1
    assert git(prod, "rev-parse", "HEAD") == antes          # o Gateway não muda


def test_quebrou_teste_do_gateway_nao_entra(esteira):
    _, sdlc, sdlc_qa, estado = esteira
    estado["falhas"] = [set(), set(), set(), {"t::gw"}, {"t::gw"}]
    r = jano.entregar("sdlc:card")
    assert r["status"] == "reprovado_qa" and not (sdlc / "novo.py").exists() and not (sdlc_qa / "novo.py").exists()


def test_qa_importa_a_copia_da_esteira_e_a_prod_nao(esteira):
    prod, _, sdlc_qa, _ = esteira
    assert jano._env_de(jano.QA)["PYTHONPATH"] == str(sdlc_qa)
    assert "PYTHONPATH" not in jano._env_de(prod)


def test_ramo_da_esteira_abre_no_repo_dela(esteira, tmp_path, monkeypatch):
    _, sdlc, _, _ = esteira
    monkeypatch.setattr(jano_ramo, "OBRA", tmp_path / "obra")
    pasta = jano_ramo.abrir("sdlc:atlas/1")
    assert (pasta / "base.py").exists() and "atlas/1" in git(sdlc, "branch", "--list", "atlas/1")
    assert jano_ramo.fechar("sdlc:atlas/1")
