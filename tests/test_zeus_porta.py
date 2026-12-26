"""Toda app pergunta ao Zeus antes de usar a fila de IA (24/12/2026)."""
import pytest

from gateway import ai_queue, zeus_ordem, zeus_porta


def test_aprovada_passa_e_pergunta_uma_vez_por_hora(monkeypatch):
    zeus_porta._cache.clear()
    perguntas = []
    monkeypatch.setattr(zeus_ordem, "perguntar", lambda a, p: perguntas.append((a, p)) or {"aprova": True, "porque": "ok"})
    zeus_porta.passa("falador", "videos", "escrever", agora=0.0)
    zeus_porta.passa("falador", "videos", "escrever", agora=10.0)
    zeus_porta.passa("falador", None, None, agora=20.0)
    zeus_porta.passa("falador", "videos", "escrever", agora=3700.0)
    assert perguntas == [("falador", "usar a fila de IA: videos/escrever"), ("falador", "usar a fila de IA: falador/geral"),
                         ("falador", "usar a fila de IA: videos/escrever")]


def test_negada_levanta_e_nao_fica_guardada(monkeypatch):
    zeus_porta._cache.clear()
    n = []
    monkeypatch.setattr(zeus_ordem, "perguntar", lambda a, p: n.append(1) or {"aprova": False, "porque": "espere"})
    for _ in range(2):
        with pytest.raises(ai_queue.QueueDenied, match="Zeus: espere"):
            zeus_porta.passa("demo", "x", "y", agora=0.0)
    assert len(n) == 2
