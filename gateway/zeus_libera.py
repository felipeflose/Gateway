import re
import time
from . import db

KV = "zeus_liberados"
VALE_S = 3600.0
ORDEM = re.compile(r"^\s*zeus\b[,:]?\s+(libera|nega)\s+([\w-]+)\s*[.!]*\s*$", re.I)

def ouvir(texto, agora=None):
    m = ORDEM.match(texto or "")
    if not m:
        return None
    verbo, agente = m.groups()
    agora = time.time() if agora is None else agora
    verbo = verbo.lower()
    agente = agente.lower()
    dados = db.kv_get(KV) or {}
    if verbo == "libera":
        dados[agente] = agora + VALE_S
    elif verbo == "nega":
        dados.pop(agente, None)
    db.kv_set(KV, dados)
    return f"⚡ Zeus: {agente} {'liberado por 1 hora.' if verbo == 'libera' else 'segue negado.'}"

def liberado(agente, agora=None):
    agora = time.time() if agora is None else agora
    return agora < (db.kv_get(KV) or {}).get(agente, 0)
