import pytest

from gateway.cerbero_taxa_24h import dentro_da_meta, taxa_sucesso_24h


def test_taxa_sucesso_24h_exemplos():
    assert taxa_sucesso_24h(126, 66) == 65.6
    assert taxa_sucesso_24h(85, 15) == 85.0


def test_taxa_sucesso_24h_total_zero():
    assert taxa_sucesso_24h(0, 0) == 0.0


def test_taxa_sucesso_24h_valores_negativos():
    with pytest.raises(ValueError):
        taxa_sucesso_24h(-1, 10)
    with pytest.raises(ValueError):
        taxa_sucesso_24h(10, -1)
    with pytest.raises(ValueError):
        taxa_sucesso_24h(-5, 5)


def test_dentro_da_meta_exemplos():
    assert dentro_da_meta(65.6) is False
    assert dentro_da_meta(85.0) is True
    assert dentro_da_meta(90.0) is True
    assert dentro_da_meta(80.0, meta=80.0) is True


def test_dentro_da_meta_valores_negativos():
    with pytest.raises(ValueError):
        dentro_da_meta(-0.1)
    with pytest.raises(ValueError):
        dentro_da_meta(85.0, meta=-1.0)
