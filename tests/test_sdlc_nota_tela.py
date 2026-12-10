from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_nota_na_tela():
    assert "Nota da esteira" in T and "m.nota" in T and ".itens" in T and ".pior" in T and ".meta" in T
