"""A aba Ao Vivo abre o Olimpo com todos os agentes, alimentado pela trilha de auditoria (Felipe, 30/12/2026)."""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def test_a_aba_ao_vivo_monta_o_olimpo_e_ele_le_o_log():
    painel = (RAIZ / "gateway/panel.html").read_text()
    assert 'id="olimpoVivo"' in painel and "montarOlimpoVivo($(\"#olimpoVivo\"))" in painel
    cena = (RAIZ / "painel-anim/src/aovivo/main.tsx").read_text()
    assert "/v1/audit?limit=" in cena and (RAIZ / "gateway/static/aovivo_anim.js").stat().st_size > 100_000


def test_quem_nao_trabalha_fica_parado_e_cada_morador_tem_desenho():
    """Felipe, 30/12/2026: "se o agente está parado, ele fica parado"; personagens a partir das imagens do Olimpo."""
    pasta = RAIZ / "painel-anim/src/aovivo"
    reino, gente = (pasta / "Reino.tsx").read_text(), (pasta / "Personagem.tsx").read_text()
    assert "const t = on ? q : 0" in reino and "const T = on ? t : 0" in gente
    moradores = set(re.findall(r'(\w+): M\("', reino))
    assert moradores - set(re.findall(r"^  (\w+): \{", gente, re.M)) <= {"cerbero", "gateway", "pilulas", "egide", "tartaro"}
