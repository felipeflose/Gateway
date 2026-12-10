from pathlib import Path

P = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_aba_monta_a_animacao_uma_vez_no_topo():
    corpo = P.split("async esteira(v){", 1)[1].split("\nasync overview(v){", 1)[0]
    assert 'if(!v.querySelector("#esteira-rest"))' in corpo and 'montarEsteira(v.querySelector("#esteira-anim"))' in corpo
    assert 'v.querySelector("#esteira-rest").innerHTML=`<div class="kpis">' in corpo
    assert "v.innerHTML=`<div class=\"kpis\">" not in corpo


def test_montar_esteira_carrega_o_js_uma_vez():
    # Esteira ao Vivo v2 (10/12/2026): a cena Remotion de painel-anim/src/esteira, gerada por build_esteira.sh
    assert "function montarEsteira(el)" in P and 'sc.src="/static/esteira_anim.js?v="' in P
    assert "window.EsteiraAnim.mount(el,{api})" in P
    assert "Rode painel-anim/build_esteira.sh." in P and "window.EsteiraAoVivo.mount" not in P
    assert P.count("\nstart();\n") == 1 and P.rstrip().endswith("</html>") and "function montarFila(el)" in P
