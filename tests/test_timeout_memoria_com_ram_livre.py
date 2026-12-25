"""Tártaro (25/12/2026, família ram_oom/ai_queue): os 5 "timeout esperando memória (> 30 min)" tinham
3,1–6,9 GB livres e pressão normal — a RAM voltou, mas a porta de reentrada nunca reabriu (modelo grande
com swap alto) e a tarefa expirou como erro crítica. Com a RAM de volta, a tarefa anda em vez de falhar."""
import time

from gateway import ai_queue
from tests.test_ai_queue import FakeOllama, make_queue


def _mem(livre_gb, swap_gb):
    return {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": livre_gb,
            "swap_gb": swap_gb, "wired_gb": 2.0}


def test_grande_expirando_com_ram_livre_anda_em_vez_de_falhar(monkeypatch):
    q = make_queue(FakeOllama(), start=False)
    monkeypatch.setattr(q, "installed_models", lambda: [{"name": "qwen2.5-coder:14b", "size_gb": 9.0}])
    t = ai_queue.Task(priority=4, seq=1, task_id="t_grande", app="admin", category="sdlc",
                      title="", model="qwen2.5-coder:14b", kind="generate", status="queued",
                      blocked_reason="waiting_memory", payload={"prompt": "oi"})
    t.mem_wait_start = time.time() - (ai_queue.MAX_WAIT_S + 60)   # estourou os 30 min
    t.meta["precisa_gb"] = 10.6
    t.meta["mem_retry_at"] = 0
    q._heap.append(t)
    # RAM voltou (como nos 5 erros do Tártaro: 3–7 GB livres, pressão normal) mas o swap ainda é alto:
    # a porta apertada não abre — ainda assim, com a RAM de volta a tarefa não pode virar erro crítica
    monkeypatch.setattr(ai_queue.macmem, "estado", lambda max_age_s=0: _mem(6.4, 5.0))
    escolhida = q._escolher_proxima_no_lock()
    assert escolhida is t
    assert t.blocked_reason is None and t.status == "queued"
    assert t.future.done() is False


def test_grande_expirando_sem_ram_de_volta_falha_como_antes(monkeypatch):
    q = make_queue(FakeOllama(), start=False)
    monkeypatch.setattr(q, "installed_models", lambda: [{"name": "qwen2.5-coder:14b", "size_gb": 9.0}])
    t = ai_queue.Task(priority=4, seq=1, task_id="t_presa", app="admin", category="sdlc",
                      title="", model="qwen2.5-coder:14b", kind="generate", status="queued",
                      blocked_reason="waiting_memory", payload={"prompt": "oi"})
    t.mem_wait_start = time.time() - (ai_queue.MAX_WAIT_S + 60)
    t.meta["precisa_gb"] = 10.6
    t.meta["mem_retry_at"] = 0
    q._heap.append(t)
    # RAM continua baixa (menos de 4 GB livres): expira como antes
    monkeypatch.setattr(ai_queue.macmem, "estado", lambda max_age_s=0: _mem(2.0, 5.0))
    assert q._escolher_proxima_no_lock() is None
    assert t.status == "failed" and "timeout esperando memória" in t.error
    assert t.future.done() and isinstance(t.future.exception(), RuntimeError)