"""Pedido de prioridade que um agente faz ao Zeus (Felipe, 22/12/2026): motivo e prazo de 6 h, guardados no kv."""
import re
import time

from . import db

KV = "zeus_pedidos"
VALE_S = 6 * 3600.0
NOMES = {"prometeu": "prometeu", "atlas": "atlas", "esteira": "atlas", "sdlc": "atlas", "odisseu": "odisseu",
         "héstia": "hestia", "hestia": "hestia", "égide": "egide", "egide": "egide", "hermes": "hermes",
         "argos": "argos", "mnemosine": "mnemosine", "nêmesis": "nemesis", "nemesis": "nemesis",
         "arquimedes": "arquimedes", "deméter": "demeter", "demeter": "demeter", "sócrates": "socrates",
         "socrates": "socrates", "íris": "iris", "iris": "iris", "cérbero": "cerbero", "cerbero": "cerbero",
         "perseu": "investigador", "investigador": "investigador"}
PEDE = re.compile(r"priorid|na frente")
NAO_PEDE = re.compile(r"\b(tir[ae]|tirar|remov\w+|cancel\w+|por que)\b")


def pedir(agente, motivo, agora=None):
    motivo = (motivo or "").strip()
    if not motivo:
        raise ValueError("diga o motivo do pedido")
    if agora is None:
        agora = time.time()
    dados = db.kv_get(KV) or {}
    dados[agente] = {"motivo": motivo, "ate": agora + VALE_S}
    db.kv_set(KV, dados)
    return dados[agente]


def vigente(agente, agora=None):
    if agora is None:
        agora = time.time()
    try:
        pedido = (db.kv_get(KV) or {}).get(agente)
    except Exception:
        return None
    return pedido if pedido and agora < pedido["ate"] else None


def agente_do_texto(texto):
    low = (texto or "").lower()
    if not re.search(r"\bzeus\b", low) or not PEDE.search(low) or NAO_PEDE.search(low):
        return None
    for palavra in re.findall(r"\w+", low):
        if palavra in NOMES:
            return NOMES[palavra]
    return None
