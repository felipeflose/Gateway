"""A esteira espera as provas (Felipe, 30/12/2026), mas nunca fica parada para sempre."""
import time

import pytest

from gateway import arena_prometeu, atlas, db, leva

CARDS = [{"key": "KAN-1"}]


@pytest.fixture
def prova(monkeypatch):
    pedidos = []
    monkeypatch.setattr(arena_prometeu, "avaliar_instalados_bg", lambda m, funcoes=None: pedidos.append((m, funcoes)))
    return pedidos


def test_espera_enquanto_falta_nota_retoma_a_prova_e_solta_sozinha(prova, monkeypatch):
    faltam = ["a:7b"]
    monkeypatch.setattr(arena_prometeu, "sem_nota_de_codigo", lambda: list(faltam))
    assert leva.embarcar(CARDS) == CARDS and not prova        # sem pedido de pausa nada muda
    db.kv_set(leva.KV_PROVAS, time.time() + 3600)
    assert leva.embarcar(CARDS) == []
    assert prova == [(["a:7b"], ["codigo_patch"])]             # reinício mata a prova: a própria espera a retoma
    faltam.clear()
    assert leva.embarcar(CARDS) == CARDS and not db.kv_get(leva.KV_PROVAS)


def test_prazo_vencido_solta_mesmo_faltando_nota(prova, monkeypatch):
    monkeypatch.setattr(arena_prometeu, "sem_nota_de_codigo", lambda: ["a:7b"])
    db.kv_set(leva.KV_PROVAS, time.time() - 1)
    assert leva.embarcar(CARDS) == CARDS and not prova


def test_sem_nota_pula_quem_nao_escreve_codigo_e_prova_primeiro_quem_entrega(monkeypatch):
    monkeypatch.setattr(atlas, "_modelos_instalados_fila",
                        lambda: ["nomic-embed-text:latest", "qwen2.5vl:3b", "novo:7b", "usado:14b"])
    monkeypatch.setattr(arena_prometeu, "acerto_na_esteira", lambda *a: {"usado:14b": 0.3})
    assert arena_prometeu.sem_nota_de_codigo() == ["usado:14b", "novo:7b"]
