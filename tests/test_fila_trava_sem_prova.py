"""Modelo sem nota espera a prova na fila, sem travar os outros (Felipe, 30/12/2026)."""
import pytest

from gateway import ai_queue, arena_prometeu, db

APP = {"name": "admin", "admin": True, "manifest": {}}


def _nota(modelo, funcao):
    db.garantir_modelo(modelo)
    db.execute("INSERT INTO prometeu_provas(model, funcao, nota_pct, detalhes, medido_em) VALUES(?,?,10,'[]',1)",
               (modelo, funcao))


@pytest.fixture
def fila(monkeypatch):
    monkeypatch.setenv("GATEWAY_TRAVA_SEM_PROVA", "1")
    pedidas = []
    monkeypatch.setattr(arena_prometeu, "avaliar_instalados_bg", lambda m, funcoes=None: pedidas.append((m, funcoes)))
    monkeypatch.setattr(arena_prometeu, "provas_validas",
                        lambda: db.query("SELECT model, funcao FROM prometeu_provas"))
    arena_prometeu._prova_pedida.clear()
    q = ai_queue.AIQueue(start_worker=False)
    monkeypatch.setattr(q, "_ensure_worker", lambda: None)
    q.pedidas = pedidas
    return q


def _pedir(q, modelo, category="general", kind="generate", priority=None):
    return q.submit(APP, kind=kind, model=modelo, payload={"prompt": "oi"}, category=category, priority=priority)


def test_sem_nota_espera_outro_passa_e_solta_quando_a_nota_sai(fila):
    _nota("testado:7b", "triagem_json")
    preso = _pedir(fila, "novo:7b", priority=0)
    livre = _pedir(fila, "testado:7b", priority=3)
    assert fila._escolher_proxima_no_lock() is livre
    assert preso.status == "queued" and preso.blocked_reason == "sem_prova"
    assert fila._escolher_proxima_no_lock() is None
    assert fila.pedidas == [(["novo:7b"], list(arena_prometeu.FUNCOES))]     # pede a prova uma vez só
    _nota("novo:7b", "triagem_json")
    assert fila._escolher_proxima_no_lock() is preso and preso.blocked_reason is None


def test_pedido_de_codigo_exige_a_nota_de_codigo(fila):
    _nota("m:7b", "triagem_json")
    t = _pedir(fila, "m:7b", category="sdlc")
    assert fila._escolher_proxima_no_lock() is None and fila.pedidas == [(["m:7b"], ["codigo_patch"])]
    _nota("m:7b", "codigo_patch")
    assert fila._escolher_proxima_no_lock() is t


def test_prova_e_embedding_nunca_esperam(fila):
    for modelo, categoria, kind in (("novo:7b", "prometeu_arena", "generate"), ("novo:7b", "prova_codigo", "generate"),
                                    ("nomic-embed-text:latest", "chat", "embed")):
        t = _pedir(fila, modelo, category=categoria, kind=kind)
        assert fila._escolher_proxima_no_lock() is t


def test_urgente_preso_nao_manda_a_tarefa_em_execucao_ceder(fila):
    rodando = _pedir(fila, "novo:7b", category="prometeu_arena", priority=4)
    assert fila._escolher_proxima_no_lock() is rodando
    _pedir(fila, "outro:7b", priority=0)
    assert not fila._deve_ceder(rodando) and fila.esperando() == []


def test_modelo_de_nuvem_nao_espera_prova_local(fila):
    assert arena_prometeu.falta_prova("api/groq/qwen/x", "sdlc") == []
