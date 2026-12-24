from pathlib import Path

P = (Path(__file__).parents[1] / "gateway" / "panel.html").read_text(encoding="utf-8")


def test_painel_liga_o_rio():
    assert '<script src="/static/rio.js"></script>' in P
    assert 'await quadroRamos(v);await quadroAmbientes(v);await quadroRio(v)}' in P
    assert 'api("/v1/admin/jano/rio")' in P and 'RioJano.mount(el,d,()=>api("/v1/admin/jano/eventos"),()=>api("/v1/admin/jano/ambientes"))' in P


def test_a_cena_do_polifemo_so_aparece_com_o_dev_aberto():
    rio = (Path(__file__).parents[1] / "painel-anim" / "src" / "rio" / "Rio.tsx").read_text(encoding="utf-8")
    assert rio.count("<CenaPolifemo ") == 1
    assert "if (!dev?.ligado) return null;" in rio.split("<CenaPolifemo ")[0]
