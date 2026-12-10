from pathlib import Path

from gateway import sdlc_parte

SPEC = "Decisões\n## Parte 1 — a\nfaça\n---\n"


def test_formato_usa_o_arquivo_real(tmp_path):
    p = sdlc_parte.montar(SPEC, 1, tmp_path, ["calc.py", "b.py"], [], "", "")
    assert "caminho/do/arquivo" not in p
    assert "=== calc.py ===" in p and "=== EDITAR calc.py ===" in p and "sem repetir este modelo" in p
    assert "Arquivos que você pode escrever: calc.py, b.py" in p
