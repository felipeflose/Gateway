"""Todo pedido de IA do Panteão passa pelo Zeus antes de entrar na fila (Felipe, 24/12/2026)."""
import types
from concurrent.futures import Future

from gateway import ai_queue, panteao, prometeu, zeus_ordem


def _preparar(monkeypatch, ordem):
    pedidos = []

    class Fila:
        _worker = types.SimpleNamespace(is_alive=lambda: True)

        def submit(self, app, **k):
            pedidos.append(k)
            f = Future()
            f.set_result({"response": "feito"})
            return types.SimpleNamespace(future=f, task_id="t1", priority=3)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: Fila())
    monkeypatch.setattr(prometeu, "preparar_combate", lambda a, p, modelo_override=None: ("m", p, {}, {}))
    monkeypatch.setattr(zeus_ordem, "perguntar", lambda a, p: ordem)
    return pedidos


def test_negado_nao_entra_na_fila(monkeypatch):
    pedidos = _preparar(monkeypatch, {"aprova": False, "porque": "espere", "quem": "haiku"})
    r = panteao.pedir_llm("hestia", "limpe", "limpeza")
    assert (r["ok"], r["error"], r["task_id"]) == (False, "Zeus: espere", None) and pedidos == []


def test_aprovado_leva_a_ordem_no_pedido(monkeypatch):
    pedidos = _preparar(monkeypatch, {"aprova": True, "porque": "só o cache", "quem": "haiku"})
    assert panteao.pedir_llm("hestia", "limpe", "limpeza")["ok"] is True
    assert "[ZEUS · ORDEM] só o cache" in pedidos[0]["payload"]["prompt"]
