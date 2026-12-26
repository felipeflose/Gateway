from pathlib import Path


def test_quadro_de_ambientes_ignora_o_que_nao_e_ambiente():
    # /v1/admin/jano/ambientes traz também a Ítaca (só contagens): sem este filtro a aba do Jano quebra
    html = (Path(__file__).resolve().parents[1] / "gateway" / "panel.html").read_text(encoding="utf-8")
    assert "Object.entries(s).filter(([,e])=>e.porta).map(" in html
