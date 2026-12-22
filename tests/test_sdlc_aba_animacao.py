from pathlib import Path

P = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_aba_deixa_o_topo_para_o_palco_do_atlas():
    # 22/12/2026: a cena antiga (esteira_anim.js) saiu; o palco mitológico (mito_anim.js) mostra o Atlas no topo
    corpo = P.split("async esteira(v){", 1)[1].split("\nasync overview(v){", 1)[0]
    assert """if(!v.querySelector("#esteira-rest")){v.innerHTML='<div id="esteira-rest"></div>'}""" in corpo
    assert 'v.querySelector("#esteira-rest").innerHTML=`' in corpo and '<div class="kpis">' in corpo
    assert "v.innerHTML=`<div class=\"kpis\">" not in corpo


def test_painel_nao_carrega_mais_a_cena_antiga():
    assert "function montarEsteira(el)" not in P and "esteira_anim.js" not in P and "#esteira-anim" not in P
    assert 'esteira: { tipo: "esteira" }' in (Path(__file__).resolve().parent.parent / "painel-anim/src/mito/dados.ts").read_text()
    assert P.count("\nstart();\n") == 1 and P.rstrip().endswith("</html>") and "function montarFila(el)" in P
