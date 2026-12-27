"""Decide se uma tarefa de fundo deve esperar porque o chip está quente."""
import time

from . import db

LIGA_C, SOLTA_C = 80.0, 75.0
ESPERA_MAX_S, VALIDADE_S = 600.0, 180.0
_estado = {"quente": False}


def zerar():
    """Esquece o estado."""
    _estado["quente"] = False


def segurar(prioridade, criada_em, agora=None):
    """True se a tarefa deve esperar o chip esfriar."""
    agora = time.time() if agora is None else agora
    lido = db.one(
        "SELECT temp_c FROM memoria_leituras WHERE ts>? ORDER BY ts DESC LIMIT 1",
        (agora - VALIDADE_S,),
    )
    if not lido or lido["temp_c"] is None:
        _estado["quente"] = False
    else:
        temp = lido["temp_c"]
        if temp > LIGA_C:
            _estado["quente"] = True
        elif temp <= SOLTA_C:
            _estado["quente"] = False
    return _estado["quente"] and prioridade > 1 and agora - criada_em < ESPERA_MAX_S
