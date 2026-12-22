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


CENA = (D / "omega_cena.js").read_text(encoding="utf-8")
OMEGA = (RAIZ / "gateway/static/omega_painel.js").read_text(encoding="utf-8")


def test_omega_usa_a_cena_nova_e_continua_com_o_grafo_de_metricas():
    assert "/static/olimpo/omega_cena.js" in P
    assert "renderCenaOmega(data, st" in OMEGA and "${renderFaixaOmega()}" in OMEGA and "renderSvgGrafoMetricas(gm" in OMEGA
    assert "#090d16" not in OMEGA.split("function renderSvgGrafoMetricas", 1)[1].split("window.omSetModoGrafo", 1)[0]
    assert "conselho/felipe-original.jpg" in CENA and (D / "conselho/felipe-original.jpg").is_file()


def test_ordem_dos_guardioes_na_cena_e_o_roster():
    ordem = re.findall(r'"([\w-]+)"', CENA.split("const ORDEM = [", 1)[1].split("];", 1)[0])
    assert sorted(ordem) == sorted(panteao.PANTEAO)


def test_omega_nao_martela_o_panteao_pesado():
    # /v1/admin/panteao leva de 5 a 60 s: só em segundo plano, a cada 2 min, e nunca com a aba escondida
    assert "PESADO_MS = 120000" in CENA and "buscar(PANTEAO, PESADO_MS)" in CENA
    assert "if (document.hidden) return;" in CENA and "clearInterval(relogio)" in CENA
    assert "prefers-reduced-motion" in CSS


CONSELHO = (D / "conselho.js").read_text(encoding="utf-8")


def test_conselho_tem_os_19_agentes_do_roster_e_a_imagem_do_pacote():
    from gateway import semideuses
    figuras = CONSELHO.split("const FIGURAS = {", 1)[1].split("};", 1)[0]
    ids = re.findall(r'"?([\w-]+)"?: \["', figuras)
    assert sorted(ids) == sorted([*panteao.PANTEAO, *semideuses.SEMIDEUSES])
    assert "conselho/agentes-v1.jpg" in CONSELHO and (D / "conselho/agentes-v1.jpg").is_file()
    assert "/static/olimpo/conselho.js" in P and "renderConselho(st)" in P


def test_video_do_conselho_e_so_textura_e_para_quando_ninguem_ve():
    assert 'muted loop playsinline preload="none" aria-hidden="true"' in CONSELHO
    assert "document.hidden || matchMedia" in CONSELHO and "v.pause()" in CONSELHO
