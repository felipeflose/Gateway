"""Pedido de prioridade feito no Olimpo vai para o Zeus, e não para o agente citado."""
import pytest

from gateway import olimpo, zeus_pedido

PEDIDO = "Zeus, as provas do Prometeu podem passar na frente da esteira na fila até as LLMs estarem testadas?"


def test_classifica_como_pedido_ao_zeus():
    d = olimpo._classificar_pedido_rapido(PEDIDO)
    assert d["acao"] == "prioridade_zeus" and d["alvo"] == "prometeu"


@pytest.mark.parametrize("texto", ["Prometeu, rode a arena", "Zeus, como está o Prometeu?"])
def test_o_resto_segue_como_antes(texto):
    assert olimpo._classificar_pedido_rapido(texto) == {
        "acao": "rodar_guardiao", "alvo": "prometeu", "motivo": "comando mapeado para o guardião prometeu"}


def test_olimpo_guarda_o_pedido_e_responde_pelo_zeus(monkeypatch):
    monkeypatch.setattr(olimpo, "resumo_executivo", lambda: {"resumo_texto": "ok"})
    monkeypatch.setattr(olimpo.prometeu, "rodar_ciclo", lambda *a, **k: pytest.fail("não era para rodar o Prometeu"))
    monkeypatch.setattr(olimpo.zeus_haiku, "julgar", lambda a, m, medidas: {"aprova": True, "porque": "destrava a fila", "quem": "haiku"})
    r = olimpo.executar_pedido(PEDIDO, canal="claude", usar_llm=False)
    assert r["acao"] == "prioridade_zeus" and r["destino"] == "prometeu"
    assert "Zeus" in r["resposta"] and "prometeu" in r["resposta"]
    assert zeus_pedido.vigente("prometeu")["motivo"] == PEDIDO
    assert "destrava" in r["resposta"]


def test_haiku_negou_nada_e_guardado(monkeypatch):
    monkeypatch.setattr(olimpo, "resumo_executivo", lambda: {"resumo_texto": "ok"})
    monkeypatch.setattr(olimpo.zeus_haiku, "julgar", lambda a, m, medidas: {"aprova": False, "porque": "pode esperar", "quem": "haiku"})
    r = olimpo.executar_pedido(PEDIDO, canal="claude", usar_llm=False)
    assert r["acao"] == "prioridade_zeus" and "pode esperar" in r["resposta"]
    assert zeus_pedido.vigente("prometeu") is None
