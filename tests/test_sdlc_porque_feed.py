from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_animacao_mostra_o_porque_no_historico():
    t = (RAIZ / "gateway/static/esteira.js").read_text()
    linha = next(l for l in t.splitlines() if "est-feed" in l and "innerHTML =" in l)
    bloco = t[t.index(linha):t.index(linha) + 700]
    assert "p.porque" in bloco and "esc(p.porque)" in bloco
