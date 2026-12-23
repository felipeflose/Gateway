"""Ninguém leva código para a prod por fora do Jano: N2, N3 e o desfazer do Hércules."""
import subprocess
from pathlib import Path

import pytest

from gateway import hercules, jano

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


@pytest.mark.parametrize("quem", ["n2", "n3"])
def test_conselho_e_oraculo_entregam_pelo_jano(quem):
    arq = SCRIPTS / f"rodar_{quem}.sh"
    s = arq.read_text(encoding="utf-8")
    assert f"gateway.jano entregar {quem}/<id>" in s and f"gateway.jano_ramo abrir {quem}/<id>" in s and "é a PROD" in s
    assert "reinicie com.flose.gateway" not in s
    assert subprocess.run(["bash", "-n", str(arq)]).returncode == 0


def test_desfazer_do_hercules_passa_pelo_qa(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    g = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo,  # noqa: E731
                                  capture_output=True, text=True, check=True).stdout.strip()
    g("init", "-q", "-b", "main"), g("config", "user.name", "t"), g("config", "user.email", "t@t")
    (repo / "a.py").write_text("bom\n")
    g("add", "-A"), g("commit", "-qm", "a")
    (repo / "a.py").write_text("ruim\n")
    g("commit", "-qam", "b")
    antes, pedidos, reinicios = g("rev-parse", "HEAD"), [], []
    monkeypatch.setattr(hercules, "ROOT", repo)
    monkeypatch.setattr(hercules, "OBRA", tmp_path / "obra")
    monkeypatch.setattr(jano, "ativo", lambda: True)
    monkeypatch.setattr(jano, "entregar", lambda ramo: pedidos.append((ramo, g("show", f"{ramo}:a.py"))) or
                        {"status": "promovido"})
    assert hercules._reverter({"trabalho_id": "x1", "commit_sha": antes}, lambda: reinicios.append(1))
    assert pedidos == [("hercules/reverter-x1", "bom")] and g("rev-parse", "HEAD") == antes and not reinicios
