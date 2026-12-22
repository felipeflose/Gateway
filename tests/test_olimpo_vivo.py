"""Olimpo Vivo (docs/specs/olimpo-vivo): tokens, menu em áreas, assets e tela Conversar."""
import re
from pathlib import Path

from gateway import panteao, semideuses

RAIZ = Path(__file__).resolve().parent.parent
P = (RAIZ / "gateway/panel.html").read_text(encoding="utf-8")
D = RAIZ / "gateway/static/olimpo"
CSS = (D / "olimpo_vivo.css").read_text(encoding="utf-8")
JS = (D / "olimpo_vivo.js").read_text(encoding="utf-8")


def _agentes():
    cores = {k: v["cor"] for k, v in panteao.PANTEAO.items()}
    cores.update({a: semideuses.info_semideus(a)["cor"] for a in semideuses.ORDEM_SEMIDEUSES})
    return cores


def test_cor_de_cada_agente_e_a_do_sistema():
    assert dict(re.findall(r"--ag-([\w-]+):(#[0-9a-f]{6})", CSS)) == _agentes()


def test_todo_guardiao_e_semideus_tem_rosto():
    bloco = JS.split("const ROSTOS = new Set([", 1)[1].split("]);", 1)[0]
    assert set(re.findall(r'"([\w-]+)"', bloco)) == set(_agentes())
    for a in _agentes():
        assert (D / "rosto" / f"{a}.jpg").is_file() and (D / "cena" / f"{a}.jpg").is_file()


def test_toda_aba_esta_em_exatamente_uma_area_do_menu():
    abas = re.findall(r'\["([\w-]+)","', P.split("const TABS=[", 1)[1].split("]];", 1)[0])
    bloco = JS.split("const AREAS = [", 1)[1].split("\n  ];", 1)[0]
    nas_areas = [k for lista in re.findall(r', \[([^\]]*)\]\]', bloco) for k in re.findall(r'"([\w-]+)"', lista)]
    assert sorted([*nas_areas, "conversar"]) == sorted(abas)


def test_painel_carrega_a_fundacao_e_fixa_o_claro():
    assert 'data-theme="light"' in P and "family=Cinzel" in P and "innerHTML=menuOlimpo(TABS)" in P
    assert P.index("</style>") < P.index("/static/olimpo/olimpo_vivo.css")
    assert "--bg:#F8F5EE" in CSS and "conversar:v=>window.VIEW_CONVERSAR(v)" in P


def test_assets_citados_no_css_existem():
    for caminho in re.findall(r'url\("/static/([^"]+)"\)', CSS):
        assert (RAIZ / "gateway/static" / caminho).is_file()


def test_aba_lenta_nao_escreve_por_cima_da_aba_aberta():
    corpo = P.split("async function render(silent){", 1)[1].split("\nconst dot", 1)[0]
    assert "pedida=tab" in corpo and "if(tab!==pedida)return render(true)" in corpo


def test_iris_define_o_link_do_card_que_ela_usa():
    # linkKey morava só dentro da aba Odisseu: a aba Íris quebrava com "linkKey is not defined"
    assert "const linkKey" in (RAIZ / "gateway/static/iris_painel.js").read_text(encoding="utf-8")
