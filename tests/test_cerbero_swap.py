"""O Cérbero só libera modelo grande quando a fila também liberaria (a porta do swap)."""
import time

import pytest

from gateway import ai_queue, cerbero, macmem


def _fila(monkeypatch, swap, precisa, esperou=20):
    q = ai_queue.AIQueue(start_worker=False)
    t = ai_queue.Task(priority=0, seq=1, task_id="t_swap", app="admin", category="chat", title="t", model="m",
                      kind="generate", payload={"prompt": "x"}, created_at=time.time())
    t.blocked_reason = "waiting_memory"
    t.mem_wait_start = time.time() - esperou
    if precisa is not None:
        t.meta["precisa_gb"] = precisa
    q._heap = [t]
    monkeypatch.setattr(cerbero.ai_queue, "get_queue", lambda: q)
    monkeypatch.setattr(macmem, "estado", lambda **k: {"nivel": 1, "nome": "x", "livre_gb": 9.0,
                                                       "total_gb": 16.0, "swap_gb": swap, "wired_gb": 2.0})
    return t


def test_modelo_grande_com_swap_alto_continua_esperando(monkeypatch):
    t = _fila(monkeypatch, swap=12.0, precisa=10.0)
    assert cerbero.destravar_fila() == []
    assert t.blocked_reason == "waiting_memory"


@pytest.mark.parametrize("swap,precisa,esperou", [
    (1.0, 10.0, 20),     # sem swap, o grande entra
    (12.0, 2.0, 20),     # modelo pequeno mantém a regra de sempre
    (12.0, None, 20),    # sem tamanho conhecido também
    (6.8, 10.0, 700),    # depois de 10 min a porta da fila sobe de 7,0 para 7,5 GB
])
def test_libera_quando_a_fila_tambem_liberaria(monkeypatch, swap, precisa, esperou):
    t = _fila(monkeypatch, swap, precisa, esperou)
    assert len(cerbero.destravar_fila()) == 1
    assert t.blocked_reason is None


def test_grande_na_beira_da_porta_espera_antes_dos_10_minutos(monkeypatch):
    t = _fila(monkeypatch, swap=6.8, precisa=10.0, esperou=20)
    assert cerbero.destravar_fila() == []
    assert t.blocked_reason == "waiting_memory"
