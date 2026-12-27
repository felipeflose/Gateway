"""Testes para o KPI de nota média pós-auditoria do Odisseu."""

from gateway.odisseu_kpi import calcular_kpi_nota_media


def test_nota_media_acima_da_meta():
    assert calcular_kpi_nota_media([90, 88, 86]) == {
        "media": 88.0,
        "amostra": 3,
        "meta": 85.0,
        "dentro_da_meta": True,
    }


def test_nota_media_abaixo_da_meta():
    assert calcular_kpi_nota_media([80, 70]) == {
        "media": 75.0,
        "amostra": 2,
        "meta": 85.0,
        "dentro_da_meta": False,
    }


def test_nota_media_igual_a_meta():
    assert calcular_kpi_nota_media([80, 90], meta=85.0) == {
        "media": 85.0,
        "amostra": 2,
        "meta": 85.0,
        "dentro_da_meta": True,
    }


def test_lista_vazia():
    assert calcular_kpi_nota_media([]) == {
        "media": None,
        "amostra": 0,
        "meta": 85.0,
        "dentro_da_meta": False,
    }


def test_ignora_none_e_valores_nao_numericos():
    assert calcular_kpi_nota_media([90, None, "80", True, False, 86, {}, []]) == {
        "media": 88.0,
        "amostra": 2,
        "meta": 85.0,
        "dentro_da_meta": True,
    }


def test_apenas_valores_invalidos():
    assert calcular_kpi_nota_media([None, "abc", True]) == {
        "media": None,
        "amostra": 0,
        "meta": 85.0,
        "dentro_da_meta": False,
    }
