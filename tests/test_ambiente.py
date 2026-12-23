import pytest

from gateway import ambiente as a


@pytest.mark.parametrize("env,nome", [
    ({}, "prod"), ({"GATEWAY_AMBIENTE": ""}, "prod"), ({"GATEWAY_AMBIENTE": "prod"}, "prod"),
    ({"GATEWAY_AMBIENTE": " QA "}, "qa"), ({"GATEWAY_AMBIENTE": "dev"}, "dev"),
    ({"GATEWAY_AMBIENTE": "homolog"}, "dev"),
])
def test_ambiente(env, nome):
    assert a.ambiente(env) == nome


@pytest.mark.parametrize("nome,porta,banco,efeitos", [
    ("prod", 3050, "gateway_db", True), ("qa", 3060, "gateway_qa_db", False),
    ("dev", 3070, "gateway_dev_db", False),
])
def test_porta_banco_e_efeitos(nome, porta, banco, efeitos):
    env = {"GATEWAY_AMBIENTE": nome}
    assert a.porta(env) == porta
    assert a.banco(env) == banco
    assert a.efeitos_externos(env) is efeitos
