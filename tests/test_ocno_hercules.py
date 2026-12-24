"""Caronte é agente; o vilão da queda de rede é Ocno (gateway/static/hercules_painel.js)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
S = (RAIZ / "gateway/static/hercules_painel.js").read_text(encoding="utf-8")


def test_monstro_da_rede_e_ocno():
    assert 'rede_http: "Ocno"' in S
    assert "Caronte" not in S


def test_outros_monstros_ficam():
    assert 'git_worktree: "Hidra"' in S and 'ssd_disco: "Cronos"' in S
