"""Caronte é agente; o vilão da queda de rede é Ocno (painel-anim/src/mito/tartaro/dados.ts)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
S = (RAIZ / "painel-anim/src/mito/tartaro/dados.ts").read_text(encoding="utf-8")


def test_queda_de_rede_e_ocno():
    assert 'rede_http: { nome: "Ocno", erro: "queda de rede"' in S
    assert "Caronte" not in S
    assert "burro" in S


def test_outros_moradores_ficam():
    assert 'nome: "Cronos"' in S and 'nome: "Nix"' in S and "export function abismoDe" in S
