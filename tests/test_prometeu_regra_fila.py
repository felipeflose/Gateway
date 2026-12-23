"""Regra: todo agente que chega na fila pede a LLM ao Prometeu; prova de modelo roda o modelo testado."""
import pytest

from gateway import prometeu

ADMIN = {"name": "admin", "admin": True, "manifest": {}}


@pytest.fixture(autouse=True)
def regra(monkeypatch):
    monkeypatch.setenv("PROMETEU_REGRA", "1")
    monkeypatch.setattr(prometeu, "preparar_combate", lambda ag, p: (f"do-{ag}", p, {}, {}))
    monkeypatch.setattr(prometeu, "escolher_arma_para_tarefa", lambda funcao, **k: {"model": f"para-{funcao}"})
    prometeu._PEDIDOS.clear()


def _pede(app=ADMIN, kind="generate", payload=None, category="atlas", caller="atlas"):
    return prometeu.llm_para_fila(app, kind, "pedido:7b", payload or {"prompt": "oi"}, category, caller)


def test_agente_do_panteao_recebe_o_modelo_dele():
    assert _pede() == "do-atlas"


def test_agente_de_app_recebe_escolha_de_texto():
    falador = {"name": "falador", "manifest": {}}
    assert _pede(falador, category="general", caller="agente_news_watcher") == "para-analise"


def test_fora_da_regra_mantem_o_pedido():
    assert _pede(category="prometeu_arena", caller="prometeu_arena") == "pedido:7b"
    assert _pede(category="sdlc", caller=None) == "pedido:7b"
    assert _pede(kind="embed") == "pedido:7b"
    assert _pede(payload={"messages": [], "tools": [{}]}) == "pedido:7b"
    assert _pede(category="admin", caller=None) == "pedido:7b"


def test_so_troca_por_modelo_que_a_app_pode_usar():
    app = {"name": "falador", "manifest": {"ai": {"models": ["pedido:7b"]}}}
    assert _pede(app, category="general", caller="agente_x") == "pedido:7b"


def test_falha_do_prometeu_nao_para_a_fila(monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("sem arsenal")
    monkeypatch.setattr(prometeu, "preparar_combate", quebra)
    assert _pede() == "pedido:7b"
