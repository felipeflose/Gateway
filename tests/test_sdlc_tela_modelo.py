from pathlib import Path

R = Path(__file__).resolve().parent.parent / "gateway"
T = (R / "static/esteira.html").read_text()
P = (R / "panel.html").read_text()


def test_tela_usa_as_cores_do_painel():
    raiz = next(l for l in P.splitlines() if l.startswith(":root{"))
    assert raiz in T and "prefers-color-scheme:dark" in T
    assert "#111" not in T and "#1c1c1c" not in T


def test_tela_tem_cabecalho_e_main_do_gateway():
    assert "<header>" in T and "🛰️ Gateway" in T and 'href="/"' in T
    assert T.count("<main>") == 1 and T.count("</main>") == 1
    assert T.count('class="tbl"') == 2 and T.count("</div>\n</main>") == 1
    assert 'id="demandas"' in T and 'id="esteira"' in T and T.count("setInterval(fetchStatus, 5000);") == 1
