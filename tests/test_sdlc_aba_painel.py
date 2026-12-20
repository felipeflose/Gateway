from pathlib import Path

P = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_aba_da_esteira_logo_depois_da_fila_de_ia():
    assert '["ai","Fila de IA"],["cerbero","🐺 Cérbero"],["esteira","Esteira SDLC"],["atlas","🏛️ Atlas"],["modelos","Modelos"]' in P


def test_aba_no_padrao_da_fila_de_ia():
    assert 'async esteira(v){const d=await api("/v1/admin/sdlc")' in P
    corpo = P.split("async esteira(v){", 1)[1].split("\nasync overview(v){", 1)[0]
    assert corpo.count('<div class="card kpi">') >= 5 and '<div class="kpis">' in corpo
    for txt in ("u.demandas", "d.execucoes", "m.partes_por_modelo", "Modelos trabalhando", "/v1/admin/sdlc/${esc(e.key)}/aplicar"):
        assert txt in corpo


def test_o_resto_do_painel_continua_inteiro():
    assert P.count("const VIEWS={") == 1 and 'async overview(v){const o=await api("/v1/overview");' in P
    assert len(P.splitlines()) > 250 and P.rstrip().endswith("</html>")
