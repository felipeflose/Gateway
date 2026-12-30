"""A aba Ao Vivo abre o Olimpo com todos os agentes, alimentado pela trilha de auditoria (Felipe, 30/12/2026)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def test_a_aba_ao_vivo_monta_o_olimpo_e_ele_le_o_log():
    painel = (RAIZ / "gateway/panel.html").read_text()
    assert 'id="olimpoVivo"' in painel and "montarOlimpoVivo($(\"#olimpoVivo\"))" in painel
    cena = (RAIZ / "painel-anim/src/aovivo/main.tsx").read_text()
    assert "/v1/audit?limit=" in cena and (RAIZ / "gateway/static/aovivo_anim.js").stat().st_size > 100_000
