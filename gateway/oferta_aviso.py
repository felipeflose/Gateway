"""Aviso de que falta IA para uma função no Tártaro, no Olimpo e no card."""
import logging
import re
import time

from . import db, tartaro

log = logging.getLogger("gateway.oferta_aviso")
KV = "oferta_ia_avisos"
DIA = 86400.0


def card_do_titulo(titulo):
    m = re.search(r"\bKAN-\d+\b", titulo or "")
    return m.group(0) if m else None


def avisar(funcao, motivo, quem, card=None, jira=None, agora=None):
    if agora is None:
        agora = time.time()
    dados = db.kv_get(KV) or {}
    chave = f"{funcao}|{card or ''}"
    if chave in dados and agora - dados[chave] < DIA:
        return False
    novos = {k: v for k, v in dados.items() if agora - v < DIA}
    novos[chave] = agora
    db.kv_set(KV, novos)
    texto = f"Ainda não temos IA para {funcao}. Quem pediu: {quem}. Motivo: {motivo}"
    tartaro.registrar_erro(
        origem="prometeu",
        erro_bruto=texto,
        agente="prometeu",
        acao_origem="sem_ia",
        categoria_erro="desconhecido",
        severidade="alta",
        motivo=motivo,
    )
    db.execute(
        "INSERT INTO olimpo_conversas(canal, papel, conteudo, acao_executada, destino, criado_em) VALUES(?,?,?,?,?,?)",
        ("prometeu", "assistant", texto, "sem_ia", "prometeu", agora),
    )
    if card and jira is not None:
        try:
            jira.comentar(card, f"🔥 Prometeu: ainda não temos IA para {funcao}. Motivo: {motivo}")
        except Exception:
            log.exception("sem_ia: o comentário no card %s falhou", card)
    return True
