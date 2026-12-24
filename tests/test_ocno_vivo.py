"""Caronte é agente; o vilão da queda de rede é Ocno (gateway/static/olimpo/tartaro_vivo.js)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
S = (RAIZ / "gateway/static/olimpo/tartaro_vivo.js").read_text(encoding="utf-8")


def test_queda_de_rede_e_ocno():
    assert 'rede_http: ["Ocno", "queda de rede"]' in S
    assert "Caronte" not in S


def test_outros_viloes_ficam():
    assert 'git_worktree: ["Hidra", "conflito no git"]' in S and 'desconhecido: ["Nix", "erro sem nome"]' in S
