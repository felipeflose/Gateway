"""Porta do Zeus: app pergunta antes de usar a fila de IA; o "sim" vale 1 hora (24/12/2026)."""
import time

from . import ai_queue, zeus_ordem

VALE_S = 3600.0
_cache = {}


def passa(app, categoria, acao, agora=None):
    agora = time.time() if agora is None else agora
    pergunta = f"usar a fila de IA: {categoria or app}/{acao or 'geral'}"
    if _cache.get((app, pergunta), 0) > agora:
        return
    r = zeus_ordem.perguntar(app, pergunta)
    if not r["aprova"]:
        raise ai_queue.QueueDenied(f"Zeus: {r['porque']}")
    _cache[(app, pergunta)] = agora + VALE_S
