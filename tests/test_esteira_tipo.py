from pathlib import Path

HTML = Path(__file__).resolve().parents[1] / "gateway" / "static" / "esteira.html"


def _html():
    return HTML.read_text(encoding="utf-8")


def _linha_demandas():
    for linha in _html().splitlines():
        if 'getElementById("demandas")' in linha or 'id="demandas"' in linha:
            return linha
    return ""


def test_tabela_demandas_tem_coluna_tipo():
    assert '<th>Card</th><th>Tipo</th>' in _html()


def test_linha_da_demandas_usa_d_tipo():
    assert "d.tipo" in _html()


def test_tipo_mostra_bug_feature_ou_traco():
    html = _html()
    assert '"Bug"' in html
    assert '"Feature"' in html
    assert '"-"' in html
