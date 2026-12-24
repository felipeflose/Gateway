"""Baixa da fila parada: nada é apagado, o que volta reabre, e dá para desfazer."""
import time

from gateway import db, tartaro


def _registra(texto: str, quando: float) -> str:
    return tartaro.registrar_erro(origem="teste_baixa", erro_bruto=texto, criado_em=quando,
                                  capturar_infra=False)["erro_id"]


def _status(eid: str) -> str:
    return db.one("SELECT status FROM tartaro_erros WHERE erro_id=?", (eid,))["status"]


def test_baixa_so_o_parado_reabre_o_que_volta_e_desfaz():
    velho = _registra("falha velha que parou de repetir zzz", time.time() - 3 * 86400)
    novo = _registra("falha de agora que ainda acontece www", time.time())
    ids = tartaro.dar_baixa(24)
    assert velho in ids and novo not in ids
    assert _status(velho) == "ignorado" and _status(novo) == "aberto"

    _registra("falha velha que parou de repetir zzz", time.time() - 3 * 86400)   # histórico relido
    assert _status(velho) == "ignorado"

    voltou = _registra("falha velha que parou de repetir zzz", time.time())      # voltou a acontecer
    assert _status(voltou) == "aberto"                  # o registro é por hora: outro horário, outro registro

    mesmo = _registra("falha da hora corrente jjj", time.time())
    assert mesmo in tartaro.dar_baixa(0)
    assert _status(_registra("falha da hora corrente jjj", time.time())) == "aberto"   # mesmo registro, reaberto

    outro = _registra("outra falha parada kkk", time.time() - 3 * 86400)
    ids = tartaro.dar_baixa(24)
    tartaro.desfazer_baixa(ids)
    assert _status(outro) == "aberto"
