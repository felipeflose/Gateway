"""Felipe, 22/12/2026: modelo sem as 6 provas só é baixado se o Zeus der prioridade a quem pede; fica enquanto usa (1 h)."""
import json
import time

import pytest

from gateway import ai_queue, arena_prometeu, db, disco, hestia, zeus
from tests.conftest import pais
from tests.test_hestia_honesta import _Fila, _prova


@pytest.fixture
def placar(monkeypatch):
    p = {"atlas": {"sobe": 1}, "agente_juri": {"sobe": 0}, "prometeu": {"sobe": 0}}
    monkeypatch.setattr(zeus, "placar", lambda: p)
    return p


def _fila(baixados):
    q = ai_queue.AIQueue.__new__(ai_queue.AIQueue)
    q.installed_models = lambda: []
    q.pull = lambda m: (baixados.append(m) or True, "")
    return q


def _tarefa(model, category, caller=None, kind="generate"):
    return ai_queue.Task(priority=1, seq=1, task_id="t", app="falador", category=category, title="", model=model,
                         kind=kind, status="running", meta={"caller": caller} if caller else {})


def test_so_quem_o_zeus_adianta_baixa_modelo_sem_provas(placar):
    baixados = []
    q = _fila(baixados)
    q._ensure_model(_tarefa("phi4:14b", "sdlc"))                         # atlas: com prioridade
    q._ensure_model(_tarefa("novo:3b", "prometeu_arena"))                # prova: sempre pode
    q._ensure_model(_tarefa("nomic-embed-text", "rag", kind="embed"))    # não faz as provas
    with pytest.raises(RuntimeError, match="Zeus"):
        q._ensure_model(_tarefa("phi4:14b", "videos", "agente_juri"))
    with pytest.raises(RuntimeError, match="Zeus"):
        q._ensure_model(_tarefa("phi4:14b", "investigador"))
    assert baixados == ["phi4:14b", "novo:3b", "nomic-embed-text"]
    _prova("phi4:14b", list(arena_prometeu.FUNCOES))                      # com as 6 provas, qualquer um baixa
    q._ensure_model(_tarefa("phi4:14b", "videos", "agente_juri"))
    assert baixados[-1] == "phi4:14b"


def test_zeus_sem_placar_nao_para_a_fila(placar):
    placar.clear()
    baixados = []
    _fila(baixados)._ensure_model(_tarefa("phi4:14b", "videos", "agente_juri"))
    assert baixados == ["phi4:14b"]


def _pedido(model, category, ha_s, caller=None):
    pais(apps=["falador"], modelos=[model])
    tid = f"{model}-{category}-{caller}"
    db.execute("INSERT INTO ai_tasks(task_id,app,category,model,kind,priority,status,created_at,finished_at) VALUES(?,?,?,?,?,?,?,?,?)",
               (tid, "falador", category, model, "generate", 1, "completed", time.time() - ha_s - 60, time.time() - ha_s))
    db.execute("INSERT INTO ai_task_io(task_id,meta,gravado_em) VALUES(?,?,?)", (tid, json.dumps({"caller": caller}), time.time()))


def test_modelo_fica_uma_hora_depois_do_ultimo_pedido_com_prioridade(placar, monkeypatch):
    monkeypatch.setattr(arena_prometeu, "em_prova", lambda: set())
    _pedido("phi4:14b", "sdlc", 600)
    _pedido("velho:7b", "sdlc", 4000)
    _pedido("juri:7b", "videos", 60, "agente_juri")
    q = _Fila([(n, 48) for n in ("phi4:14b", "velho:7b", "juri:7b")])
    hestia.tirar_sem_provas(q)
    assert q.apagados == ["velho:7b", "juri:7b"]
    monkeypatch.setattr(disco, "guardar_modelos", lambda: False)         # o conftest desliga esta limpeza
    monkeypatch.setattr(disco, "producao", lambda q=None: set())
    q = _Fila([(n, 48) for n in ("phi4:14b", "velho:7b")])
    assert disco.apagar_modelos_ociosos(q) == ["velho:7b"]               # o vigia do disco respeita o mesmo prazo
    assert disco.pode_apagar_depois_de_usar("velho:7b") is True
    _pedido("leve:3b", "sdlc", 5)
    assert disco.pode_apagar_depois_de_usar("leve:3b") is False


def test_fila_nao_apaga_entre_uma_pergunta_e_outra_da_prova(placar, monkeypatch):
    """22/12/2026: a fila apagava e baixava o modelo a cada pergunta da prova (64 downloads em 2 h)."""
    monkeypatch.setattr(disco, "guardar_modelos", lambda: False)
    monkeypatch.setattr(disco, "producao", lambda q=None: set())
    monkeypatch.setattr(arena_prometeu, "em_prova", lambda: {"provando:1b"})
    db.garantir_modelo("garimpo:1b")
    db.execute("INSERT INTO garimpo(model, status) VALUES('garimpo:1b', 'baixando')")
    _prova("metade:1b", list(arena_prometeu.FUNCOES)[:2])
    _prova("completo:1b", list(arena_prometeu.FUNCOES))
    for m in ("provando:1b", "garimpo:1b", "metade:1b"):
        assert disco.pode_apagar_depois_de_usar(m) is False
    assert disco.pode_apagar_depois_de_usar("completo:1b") is True       # terminou: vale a regra normal
    assert disco.pode_apagar_depois_de_usar("parado:1b") is True
    q = _Fila([(m, 48) for m in ("provando:1b", "garimpo:1b", "metade:1b", "parado:1b")])
    assert disco.apagar_modelos_ociosos(q) == ["parado:1b"]


def test_so_100_em_tudo_ou_o_zeus_segura(placar, monkeypatch):
    """22/12/2026: "os agentes precisam te convencer e Zeus precisa deixar"; app ter escolhido não basta."""
    monkeypatch.setattr(disco, "guardar_modelos", lambda: False)
    monkeypatch.setattr(disco, "producao", lambda q=None: {"comum:7b": ["app"]})
    monkeypatch.setattr(zeus, "segura_no_ssd", lambda m: m == "zeus:7b")
    for m in ("cheio:7b", "comum:7b", "zeus:7b"):
        _prova(m, list(arena_prometeu.FUNCOES))
    db.execute("UPDATE prometeu_provas SET nota_pct=100 WHERE model='cheio:7b'")
    q = _Fila([(m, 48) for m in ("cheio:7b", "comum:7b", "zeus:7b")])
    assert [disco.pode_apagar_depois_de_usar(m, q) for m in ("cheio:7b", "comum:7b", "zeus:7b")] == [False, True, False]
    assert disco.apagar_modelos_ociosos(q) == ["comum:7b"]
    db.execute("UPDATE prometeu_provas SET nota_pct=99 WHERE model='cheio:7b' AND funcao='juiz_kpi'")
    assert disco.nota_cheia("cheio:7b") is False
