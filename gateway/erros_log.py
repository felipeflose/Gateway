"""Todo erro atravessa com o Caronte para o Tártaro, com o motivo (Felipe, 25/12/2026).

O que passa pela auditoria já ia. Faltava o que só ia para o log: exceção em thread, `log.warning("...: %s", e)`,
`log.exception`. Este coletor pega esses e registra; quem chama o Caronte é o próprio `tartaro.registrar_erro`.
"""
import logging
import os
import threading
import time
import traceback

from . import tartaro

POR_MINUTO = 60      # enxurrada não pode virar mais um peso no Mac (o Tártaro já junta os iguais)
_dentro = threading.local()
_janela = [0.0, 0]


def _excecao(r: logging.LogRecord):
    if r.exc_info and r.exc_info[1] is not None:
        return r.exc_info[1]
    args = r.args if isinstance(r.args, tuple) else (r.args,)
    return next((a for a in args if isinstance(a, BaseException)), None)


def _quem(r: logging.LogRecord) -> str:
    """A moeda que o Caronte cobra: o agente citado na mensagem, o do módulo, ou o próprio Gateway."""
    from . import caronte
    args = r.args if isinstance(r.args, tuple) else (r.args,)
    citados = [a for a in args if isinstance(a, str)] + [r.name.split(".")[-1].split("_")[0]]
    return next((q for q in map(caronte.agente_valido, citados) if q), "gateway")


class ParaOCaronte(logging.Handler):
    def emit(self, r: logging.LogRecord) -> None:
        if getattr(_dentro, "sim", False) or not r.name.startswith(("gateway", "sdlc", "uvicorn.error")):
            return
        e = _excecao(r)
        if r.levelno < logging.ERROR and not (e is not None and r.levelno >= logging.WARNING):
            return
        agora = time.time()
        if agora - _janela[0] > 60:
            _janela[0], _janela[1] = agora, 0
        _janela[1] += 1
        if _janela[1] > POR_MINUTO:
            return
        _dentro.sim = True
        try:
            motivo = r.getMessage()
            if e is not None:
                onde = traceback.extract_tb(e.__traceback__)[-1:] if e.__traceback__ else []
                motivo += f" [{type(e).__name__}: {e}" + "".join(f" em {os.path.basename(f.filename)}:{f.lineno}" for f in onde) + "]"
            modulo = r.name.split(".")[-1]
            tartaro.registrar_erro(origem=modulo, agente=_quem(r), erro_bruto=motivo, solicitante=_quem(r),
                                   acao_origem=f"{r.module}.{r.funcName}:{r.lineno}")
        except Exception:      # noqa: BLE001 — o coletor nunca derruba quem estava logando
            pass
        finally:
            _dentro.sim = False


def ligar() -> bool:
    raiz = logging.getLogger()
    if os.environ.get("GATEWAY_ERROS_LOG", "1") == "0" or any(isinstance(h, ParaOCaronte) for h in raiz.handlers):
        return False
    raiz.addHandler(ParaOCaronte())
    antes = threading.excepthook

    def na_thread(a):
        logging.getLogger("gateway.thread").error("thread %s morreu: %s", a.thread.name if a.thread else "?",
                                                  a.exc_value, exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
        antes(a)
    threading.excepthook = na_thread
    return True
