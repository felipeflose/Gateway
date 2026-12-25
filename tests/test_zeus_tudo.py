"""Todo pedido de modelo passa pelo Zeus, e todo erro do log chega ao Tártaro pelo Caronte (25/12/2026)."""
import logging

import pytest

from gateway import ai_queue, db, erros_log, garimpo, zeus_ordem, zeus_porta


@pytest.fixture
def pergunta(monkeypatch):
    vistos, resposta = [], {"aprova": False, "porque": "agora não", "quem": "respostas"}
    monkeypatch.setattr(zeus_porta, "_cache", {})
    monkeypatch.setattr(zeus_ordem, "perguntar", lambda a, p: vistos.append((a, p)) or dict(resposta))
    return vistos


def _pedir(q, caller="hercules", categoria="hercules"):
    return q.submit({"name": "admin", "admin": True, "manifest": {}}, kind="generate", model="m:1b",
                    payload={"prompt": "x"}, category=categoria, caller=caller)


def test_nao_entra_na_fila_sem_o_zeus(pergunta):
    q = ai_queue.AIQueue(start_worker=False)
    with pytest.raises(ai_queue.QueueDenied, match="Zeus: agora não"):
        _pedir(q)
    assert pergunta == [("hercules", "usar a fila de IA: hercules/geral")] and not q._heap
    assert not db.query("SELECT 1 AS n FROM ai_tasks")


def test_o_juiz_e_quem_ja_perguntou_nao_perguntam_de_novo(pergunta):
    zeus_porta.fila({"name": "admin", "admin": True}, "zeus", "generate", "zeus")
    with zeus_porta.ja_autorizado():
        zeus_porta.fila({"name": "admin", "admin": True}, "argos", "generate", "argos")
    assert pergunta == []


def test_app_pergunta_com_o_nome_dela(pergunta):
    with pytest.raises(ai_queue.QueueDenied):
        zeus_porta.fila({"name": "falador"}, "videos", "generate", "roteirista")
    assert pergunta[0][0] == "falador"


def test_mac_quente_segura(monkeypatch):
    from gateway import talos
    monkeypatch.setattr(talos, "temperatura", lambda: 91.0)
    assert "91 °C" in zeus_porta.quente()


def test_erro_que_so_ia_para_o_log_chega_ao_tartaro_com_o_motivo():
    log = logging.getLogger("gateway.garimpo_teste")
    h = erros_log.ParaOCaronte()
    log.addHandler(h)
    try:
        log.warning("aviso comum não é erro")
        try:
            raise ValueError("disco sumiu")
        except ValueError as e:
            log.warning("garimpo: %s", e)
    finally:
        log.removeHandler(h)
    linhas = db.query("SELECT erro_bruto, explicacao, solicitante FROM tartaro_erros")
    assert len(linhas) == 1 and "disco sumiu" in linhas[0]["erro_bruto"] and "ValueError" in linhas[0]["erro_bruto"]
    assert linhas[0]["solicitante"] and "deu errado" in linhas[0]["explicacao"]      # as duas moedas pagas


def test_quem_age_sem_ia_tambem_pergunta(pergunta):
    from gateway import argos, talos, talos_apps
    assert argos._tentar_religar_app("falador") == (False, "o Zeus não autorizou")
    assert talos._aliviar(None) == ("nada", "o Zeus não autorizou", None)
    assert talos_apps.liberar() == []
    assert [a for a, _ in pergunta] == ["argos", "talos", "talos"]


def test_socrates_nao_entra_na_fila_so_para_ser_derrubado(monkeypatch):
    from gateway import cerbero, macmem, panteao
    monkeypatch.setattr(macmem, "ativo", lambda: True)
    monkeypatch.setattr(cerbero, "memoria_apertada", lambda: True)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: pytest.fail("não era para chegar na fila"))
    r = panteao.pedir_llm("socrates", "julgue", "julgar KPI x")
    assert not r["ok"] and "cancelada" in r["error"]


def test_pedido_cancelado_nao_e_reenviado_por_http(monkeypatch):
    import urllib.request
    from gateway import panteao

    class Fila:
        _worker = type("W", (), {"is_alive": lambda self: True})()

        def submit(self, *a, **k):
            raise RuntimeError("cancelada")

    monkeypatch.setattr(ai_queue, "get_queue", lambda: Fila())
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("reenviou por HTTP"))
    r = panteao.pedir_llm("argos", "x", "y")
    assert r == {**r, "ok": False, "error": "cancelada"}
