from gateway import db, tartaro

M = "coder-x:14b"


def _erra(card, texto="FAILED tests/test_x.py::test_a - AssertionError"):
    tartaro.registrar_erro(origem="sdlc", agente="atlas", solicitante="atlas", modelo=M, acao_origem=f"{card}:card",
                           erro_bruto=f"{card} caiu na esteira: {texto}", criado_em=1000.0)
    return tartaro.julgar_modelo(M, 1000.0)


def test_segundo_card_bane_e_ninguem_solta():
    db.kv_set(tartaro.KV_2, 0.0)
    assert not _erra("KAN-1")
    assert not _erra("KAN-1", "FAILED de novo, outro texto")       # o mesmo card conta uma vez
    assert not _erra("KAN-2", "ACEITE INVÁLIDO: nenhum teste executou")
    assert _erra("KAN-3")
    assert not tartaro.reabilitar_modelo(M)["ok"]
    assert tartaro.preso_pela_regra(M)


def test_nuvem_nao_e_banida():
    assert not tartaro.julgar_modelo("agy", 1000.0)
