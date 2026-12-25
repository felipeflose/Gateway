"""21/12/2026 (Tártaro, família ram_oom de core/hestia): pressão crítica do macOS é aviso do Mac, não erro do Gateway.
Só vira erro no Tártaro quando a autocura não resolveu (fila ocupada, nada ejetado, RAM baixa e swap pesado)."""
import threading
import time
from types import SimpleNamespace

import pytest

from gateway import ai_queue, audit, macmem, main, tartaro
from gateway import talos as main_talos


def _erros_ram_core():
    return [e for e in tartaro.listar_erros(categoria="ram_oom") if e["origem"] == "core"]


def _roda_uma_rodada(monkeypatch, nivel, livre_gb, swap_gb, ejetados, rodando="qwen3:1.7b"):
    """Roda uma iteração do guardião de memória (_mem_loop) com tudo falso."""
    q = ai_queue.AIQueue(ollama_url="http://ollama.test:11434", start_worker=False)
    q._active = SimpleNamespace(model=rodando) if rodando else None
    main_talos.zerar()   # aperto_novo lembra o aperto anterior por 120 s
    monkeypatch.setattr(ai_queue, "get_queue", lambda: q)
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {
        "nivel": nivel, "nome": "crítico", "total_gb": 16.0,
        "livre_gb": livre_gb, "swap_gb": swap_gb, "wired_gb": 0.0,
    })
    monkeypatch.setattr(q, "aliviar_memoria", lambda: ejetados)
    avisos = []
    monkeypatch.setattr(main.whatsapp, "notify_admin", lambda *a, **k: avisos.append(a[0]) or True)
    pare = threading.Event()

    def _fim(_s):
        pare.set()
        raise SystemExit  # encerra o laço do guardião depois de 1 rodada (SystemExit não é capturado)

    monkeypatch.setattr(main.time, "sleep", _fim)
    t = threading.Thread(target=main._mem_loop, daemon=True)
    t.start()
    assert pare.wait(5)
    return avisos


def test_pressao_critica_resolvida_e_aviso_nao_erro(monkeypatch):
    # Rajada crítica com fila ociosa: ejeta modelos e resolve — é aviso do Mac, não erro do Gateway
    _roda_uma_rodada(monkeypatch, macmem.CRITICO, livre_gb=0.85, swap_gb=7.5, ejetados=2)
    # Fila ocupada (nada ejetado) mas RAM ainda folgado e sem swap: autocura não era necessária
    _roda_uma_rodada(monkeypatch, macmem.CRITICO, livre_gb=2.5, swap_gb=0.0, ejetados=0)
    assert _erros_ram_core() == []
    evs = [e for e in audit.list_events(module="core") if e["action"] == "memory_critical"]
    assert evs == []


def test_fila_ocupada_sem_alivio_com_swap_pesado_vira_erro(monkeypatch):
    # Autocura falhou: fila ocupada, nada ejetado, RAM baixa e swap pesado — o Mac quase travou, é erro real
    _roda_uma_rodada(monkeypatch, macmem.CRITICO, livre_gb=0.85, swap_gb=7.5, ejetados=0)
    erros = _erros_ram_core()
    assert len(erros) == 1
    assert erros[0]["acao_origem"] == "memory_critical"
    assert "swap" in erros[0]["motivo"]
    evs = [e for e in audit.list_events(module="core") if e["action"] == "memory_critical"]
    assert len(evs) == 1 and evs[0]["status"] == "error"
    # sem números no bruto: a mesma rajada não vira linha nova no Tártaro a cada hora
    assert "#" not in erros[0]["erro_bruto"]

@pytest.mark.parametrize("rodando", [None, "nvidia/meta/llama"])
def test_sem_tarefa_local_o_aperto_nao_e_erro_do_gateway(monkeypatch, rodando):
    # Fila parada (ou só nuvem) e nada para ejetar: swap que sobrou e outros programas, não "fila ocupada"
    _roda_uma_rodada(monkeypatch, macmem.CRITICO, livre_gb=0.85, swap_gb=7.5, ejetados=0, rodando=rodando)
    assert _erros_ram_core() == []
    assert [e for e in audit.list_events(module="core") if e["action"] == "memory_critical"] == []
