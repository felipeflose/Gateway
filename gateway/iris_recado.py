"""Cria recado no Jira para a Íris, no máximo um por agente por hora."""
import time

from . import db


def chamar(agente, pergunta, jira=None, agora=None):
    agora = time.time() if agora is None else agora
    h = time.localtime(agora)
    if not (390 <= h.tm_hour * 60 + h.tm_min < 1320):
        return None
    dados = db.kv_get("iris_recados") or {}
    anterior = dados.get(agente)
    if anterior and agora - anterior[0] < 3600:
        return anterior[1]
    descricao = "\n".join([
        f"Pedido: decidir se {agente} pode fazer isto",
        f"Contexto: {pergunta} (o Zeus não soube autorizar)",
        "Urgência: normal",
        f"O que você espera de volta: decisão do Felipe. Para liberar, ele manda no grupo: Zeus libera {agente}",
    ])
    try:
        if jira is None:
            from sdlc.sdlc_agente import _jira
            jira = _jira()
        chave = jira.criar(
            "KAN-1",
            f"[ÍRIS] Pedido do Zeus: {agente}",
            descricao,
            ["para-iris", "fora-da-fila"],
        )
    except Exception:
        return None
    dados[agente] = [agora, chave]
    db.kv_set("iris_recados", dados)
    return chave
