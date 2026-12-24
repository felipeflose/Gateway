import pytest
from gateway.talos_revisao import deve_frear_por_swap

def test_deve_frear_por_swap():
    assert deve_frear_por_swap(False, 0) == "nenhuma"
    assert deve_frear_por_swap(True, 0) == "frear"
    assert deve_frear_por_swap(True, 1) == "aguardar"
    assert deve_frear_por_swap(True, 4) == "aguardar"
    with pytest.raises(ValueError):
        deve_frear_por_swap(True, -1)
