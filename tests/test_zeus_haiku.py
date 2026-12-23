"""O Haiku julga o pedido de prioridade pela necessidade; sem Haiku, o pedido passa."""
import types
from concurrent.futures import Future

import pytest

from gateway import ai_queue, db, zeus_haiku


@pytest.fixture
def haiku(monkeypatch):
    c = types.SimpleNamespace(pedidos=[], texto='{"aprova": true, "porque": "a prova destrava a fila"}', erro=None)

    class Fila:
        def submit(self, app, **k):
            c.pedidos.append(k)
            f = Future()
            f.set_exception(c.erro) if c.erro else f.set_result({"response": c.texto})
            return types.SimpleNamespace(future=f)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: Fila())
    monkeypatch.setattr(zeus_haiku.claude_fila, "pode_usar", lambda: (True, "ok"))
    return c


def test_aprova_pela_pista_expressa(haiku):
    assert zeus_haiku.julgar("hestia", "faltam provas") == {
        "aprova": True, "porque": "a prova destrava a fila", "quem": "haiku"}
    k = haiku.pedidos[0]
    assert (k["model"], k["caller"], k["kind"]) == ("claude/haiku", "zeus", "generate")
    assert "hestia" in k["payload"]["prompt"] and "faltam provas" in k["payload"]["prompt"]


def test_nega_quando_nao_precisa(haiku):
    haiku.texto = '```json\n{"aprova": false, "porque": "pode esperar"}\n```'
    assert zeus_haiku.julgar("argos", "quero logo") == {"aprova": False, "porque": "pode esperar", "quem": "haiku"}


def test_o_haiku_ve_quem_esta_esperando(haiku):
    db.garantir_modelo("m:1b")
    for i in range(3):
        db.execute("INSERT INTO ai_tasks(task_id,app,category,title,model,kind,priority,status,created_at) "
                   "VALUES(?,?,?,?,?,?,?,?,?)", (f"t{i}", "gateway", "videos", "x", "m:1b", "generate", 1, "queued", 1.0))
    zeus_haiku.julgar("hestia", "faltam provas")
    assert "videos: 3" in haiku.pedidos[0]["payload"]["prompt"]


@pytest.mark.parametrize("texto", ["não sei", '{"aprova": "talvez"}', "[1]", '{"porque": "x"}'])
def test_resposta_estranha_cai_na_regra(haiku, texto):
    haiku.texto = texto
    r = zeus_haiku.julgar("hestia", "faltam provas")
    assert r["aprova"] is True and r["quem"] == "regra"


def test_haiku_falhou_cai_na_regra(haiku):
    haiku.erro = RuntimeError("limite da assinatura")
    r = zeus_haiku.julgar("hestia", "faltam provas")
    assert r["aprova"] is True and r["quem"] == "regra"


def test_sem_haiku_nem_chama(haiku, monkeypatch):
    monkeypatch.setattr(zeus_haiku.claude_fila, "pode_usar", lambda: (False, "teto do dia"))
    assert zeus_haiku.julgar("hestia", "faltam provas")["quem"] == "regra" and haiku.pedidos == []


def test_o_haiku_sabe_que_vale_por_6_horas(haiku):
    """22/12/2026: negou só porque a fila estava vazia naquele instante."""
    zeus_haiku.julgar("hestia", "limpar o SSD")
    assert "fila vazia agora não é razão para negar" in haiku.pedidos[0]["payload"]["prompt"]


def test_provas_do_prometeu_sao_ordem_do_felipe_e_nao_passam_pelo_haiku(haiku):
    haiku.texto = '{"aprova": false, "porque": "fila vazia"}'
    r = zeus_haiku.julgar("prometeu", "faltam provas")
    assert r["aprova"] is True and r["quem"] == "felipe" and haiku.pedidos == []
