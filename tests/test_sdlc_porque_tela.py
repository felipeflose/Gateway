from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_painel_mostra_o_roi():
    t = (RAIZ / "gateway/panel.html").read_text()
    assert "ROI da esteira" in t and "m.roi" in t and "pct_tempo_em_falha" in t
    assert "partes_do_modelo" in t and "partes_copiadas" in t and "minutos_modelo" in t
