from pathlib import Path

P = (Path(__file__).parents[1] / "gateway" / "panel.html").read_text(encoding="utf-8")


def test_painel_liga_o_rio():
    assert '<script src="/static/rio.js"></script>' in P
    assert 'await quadroRamos(v);await quadroAmbientes(v);await quadroRio(v)}' in P
    assert 'api("/v1/admin/jano/rio")' in P and 'RioJano.mount(el,d,()=>api("/v1/admin/jano/eventos"),()=>api("/v1/admin/jano/ambientes"))' in P
