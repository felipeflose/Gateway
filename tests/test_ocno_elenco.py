"""Caronte é agente; o vilão da queda de rede é Ocno (gateway/static/olimpo/tartaro_elenco.js)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
S = (RAIZ / "gateway/static/olimpo/tartaro_elenco.js").read_text(encoding="utf-8")


def _ficha():
    return next(l for l in S.splitlines() if l.strip().startswith("rede_http:"))


def test_boneco_nao_e_mais_o_barqueiro():
    f = _ficha()
    assert "remo" not in f and "caveira" not in f and "capuz" not in f
    assert 'arma: "chicote"' in f and "barba" in f


def test_outros_bonecos_ficam():
    assert "git_worktree: {" in S and "desconhecido: {" in S and "remo(c)" in S
