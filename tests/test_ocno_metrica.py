"""Caronte é agente; o vilão da queda de rede é Ocno (gateway/hercules_perf_metricas.py)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
S = (RAIZ / "gateway/hercules_perf_metricas.py").read_text(encoding="utf-8")


def test_metrica_da_rede_cita_ocno():
    assert "Monstros `rede_http` (Ocno) abertos no Tártaro" in S
    assert "(Caronte)" not in S


def test_outras_metricas_ficam():
    assert "hp06_cat_timeout_abertos" in S and "(Hidra)" in S
