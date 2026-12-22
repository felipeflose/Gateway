"""Palco mitológico de cada aba do painel (painel-anim/src/mito -> gateway/static/mito_anim.js)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
P = (RAIZ / "gateway/panel.html").read_text()


def test_palco_fica_fora_do_view_para_o_render_nao_apagar():
    # o render das abas reescreve o #view inteiro; o palco mora antes dele
    assert '<div id="mito-anim"' in P
    assert P.index('<div id="mito-anim"') < P.index('<main id="view"></main>')


def test_monta_uma_vez_depois_do_login():
    assert "function montarMito(el){if(!el||el._desmontar)return;" in P
    assert 'sc.src="/static/mito_anim.js?v="' in P and "window.MitoAnim.mount(el,{api})" in P
    corpo_start = P.split("function start(){", 1)[1].split("\nfunction go(k){", 1)[0]
    assert corpo_start.rstrip().endswith('go(tab);montarMito($("#mito-anim"))}')
    assert P.count("\nstart();\n") == 1 and P.rstrip().endswith("</html>")


def test_panteao_pesado_e_pedido_uma_vez_so():
    # /v1/admin/panteao leva de 5 a 60 s: o api() guarda a resposta e o palco lê dela, sem pedir de novo
    # (vale para /arquitetura também): o api() guarda toda resposta de GET em window._gw[rota]
    assert 'if(!opt.method){window._gw=window._gw||{};window._gw[path]={t:Date.now(),d}}return d}' in P
    w = (RAIZ / "painel-anim/src/mito/Widget.tsx").read_text()
    assert "_gw" in w and "const CACHE_MS = 120000;" in w and "pedindo[rota]" in w


def test_fila_continua_com_a_animacao_dela():
    assert "function montarFila(el)" in P


def test_bundle_existe_e_e_o_widget_do_mito():
    js = RAIZ / "gateway/static/mito_anim.js"
    assert js.exists() and js.stat().st_size > 100_000
    assert "MitoAnim" in js.read_text(errors="ignore")[:200]


def test_talos_tem_a_cena_dele_no_pacote_publicado():
    # sem rodar o build_mito.sh depois de mexer na fonte, a aba do Talos ficaria sem palco
    assert 'talos: { tipo: "talos" }' in (RAIZ / "painel-anim/src/mito/dados.ts").read_text()
    js = (RAIZ / "gateway/static/mito_anim.js").read_text(errors="ignore")
    assert "/v1/talos" in js and "FILA FREADA" in js


def test_esteira_tem_o_atlas_no_pacote_publicado():
    # sem rodar o build_mito.sh depois de mexer na fonte, a aba da Esteira ficaria sem palco
    assert 'esteira: { tipo: "esteira" }' in (RAIZ / "painel-anim/src/mito/dados.ts").read_text()
    js = (RAIZ / "gateway/static/mito_anim.js").read_text(errors="ignore")
    assert "que carrega a esteira" in js and "PAROU EM" in js
