from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "gateway" / "panel.html").read_text(encoding="utf-8")


def test_aba_esteira_mostra_bug_e_feature():
    assert "🐞 Bug</span>" in HTML and "✨ Feature</span>" in HTML
    assert 'listaFila("bug"' in HTML and 'listaFila("feature"' in HTML
