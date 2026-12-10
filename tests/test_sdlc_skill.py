from pathlib import Path

from gateway import sdlc_skill


def test_le_a_skill_do_coder():
    t = sdlc_skill.texto()
    assert t.startswith("# COMO VOCÊ TRABALHA NA ESTEIRA") and "=== fim ===" in t


def test_sem_arquivo_devolve_vazio(tmp_path):
    assert sdlc_skill.texto(tmp_path / "nada.md") == ""
    (tmp_path / "s.md").write_text("oi\n")
    assert sdlc_skill.texto(tmp_path / "s.md") == "oi\n"
