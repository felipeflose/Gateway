import pytest
from gateway.esteira_filas import EsteiraFilas

def test_fifo_por_estacao():
    f = EsteiraFilas()
    f.empilhar('codigo', 'KAN-1')
    f.empilhar('codigo', 'KAN-2')
    assert f.retirar('codigo') == 'KAN-1'
    assert f.retirar('codigo') == 'KAN-2'

def test_independencia_entre_estacoes():
    f = EsteiraFilas()
    f.empilhar('spec', 'KAN-3')
    f.empilhar('card', 'KAN-4')
    assert f.retirar('spec') == 'KAN-3'
    assert f.retirar('card') == 'KAN-4'

def test_retirar_de_fila_vazia_retorna_none():
    f = EsteiraFilas()
    assert f.retirar('spec') is None

def test_estacao_invalida_levanta_valueerror():
    f = EsteiraFilas()
    with pytest.raises(ValueError):
        f.empilhar('invalid', 'KAN-5')
    with pytest.raises(ValueError):
        f.retirar('invalid')
    with pytest.raises(ValueError):
        f.tamanho('invalid')

def test_card_id_vazio_levanta_valueerror():
    f = EsteiraFilas()
    with pytest.raises(ValueError):
        f.empilhar('spec', '')
    with pytest.raises(ValueError):
        f.empilhar('spec', '   ')
