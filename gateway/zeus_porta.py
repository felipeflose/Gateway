"""Porta do Zeus: app pergunta antes de usar a fila de IA; o "sim" vale 1 hora (24/12/2026)."""
import contextlib
import logging
import subprocess
import threading
import time

from . import ai_queue, zeus_ordem

log = logging.getLogger("gateway.zeus_porta")
VALE_S = 3600.0
_cache = {}
_aqui = threading.local()
DA_CASA = ("admin", "gateway")      # nas linhas do próprio Gateway quem pede é o agente, não a app


@contextlib.contextmanager
def ja_autorizado():
    """Quem já perguntou ao Zeus (pedir_llm) não pergunta de novo na porta da fila."""
    antes = getattr(_aqui, "ok", False)
    _aqui.ok = True
    try:
        yield
    finally:
        _aqui.ok = antes


def fila(app, category, kind, caller, acao=None):
    """A porta da fila: todo pedido de modelo passa pelo Zeus (Felipe, 25/12/2026: "TODOS os agentes")."""
    if getattr(_aqui, "ok", False):
        return
    nome = app["name"]
    agente = (caller or category or nome) if (nome in DA_CASA or app.get("admin")) else nome
    agente = str(agente).strip().lower()
    if agente != "zeus":      # o juiz do Zeus também usa a fila: sem isto ele perguntaria a si mesmo sem fim
        passa(agente, category, acao)


def pode(agente, pergunta, agora=None):
    """Para quem age sem usar IA (matar processo, ejetar, apagar, reiniciar): sem o "sim" do Zeus, não age.

    O "sim" vale 10 minutos para o mesmo pedido: o Talos olha a cada 10 s e não pode encher o registro.
    """
    agora = time.time() if agora is None else agora
    chave = (agente, "ação:" + pergunta)
    if _cache.get(chave, 0) > agora:
        return True
    try:
        r = zeus_ordem.perguntar(agente, pergunta)
    except Exception:      # noqa: BLE001 — sem resposta do Zeus, não age
        log.exception("o Zeus não respondeu a %s: %s", agente, pergunta)
        return False
    if r["aprova"]:
        _cache[chave] = agora + 600
    return bool(r["aprova"])


def quente():
    """Motivo para segurar trabalho de fundo, ou "" se o Mac aguenta."""
    from . import talos
    t = talos.temperatura()
    if t is not None and t >= talos.TEMP_MAX_C:
        return f"o chip está a {t:.0f} °C (teto {talos.TEMP_MAX_C})"
    try:
        txt = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, timeout=5).stdout
        swap = float(txt.split("used =")[1].split("M")[0].replace(",", ".")) / 1024
    except Exception:      # noqa: BLE001 — sem leitura não segura ninguém
        return ""
    limite = talos.limite_swap()
    return f"o swap está em {swap:.1f} GB (limite {limite:.1f})" if swap >= limite else ""


def passa(app, categoria, acao, agora=None):
    agora = time.time() if agora is None else agora
    pergunta = f"usar a fila de IA: {categoria or app}/{acao or 'geral'}"
    if _cache.get((app, pergunta), 0) > agora:
        return
    r = zeus_ordem.perguntar(app, pergunta)
    if not r["aprova"]:
        raise ai_queue.QueueDenied(f"Zeus: {r['porque']}")
    _cache[(app, pergunta)] = agora + VALE_S
