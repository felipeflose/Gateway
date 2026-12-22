"""Esteira não abandona pedido na fila (22/12/2026).

Antes: `pedir()` mandava prioridade 5 fixa e esperava bloqueado 30 min. Com a fila cheia de P0/P1 o pedido esperava
~2 h, o socket estourava ("timed out"), o card virava `infra_adiada` e o worker mandava OUTRO pedido igual. O antigo
ficava órfão na fila, rodava horas depois e ninguém lia a resposta.
Agora: pede sem bloquear (`wait: False`), acompanha a tarefa por `GET /v1/ai/tasks/{id}` até ela acabar e, se passar
do prazo, cancela a tarefa (DELETE) antes de desistir. A prioridade vem de `ai_category_priorities["sdlc"]` (3 se faltar).
"""
import io
import json
import urllib.error

import pytest

from gateway import db, sdlc, sdlc_parte


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def _fila(monkeypatch, estados):
    """Fila falsa: o POST devolve um task_id; cada GET devolve o próximo item de `estados`."""
    chamadas = {"post": [], "get": 0, "delete": []}
    fila = list(estados)

    def abrir(req, timeout=None):
        metodo = req.get_method()
        if metodo == "POST":
            chamadas["post"].append(json.loads(req.data))
            return _Resp(json.dumps({"ok": True, "task_id": "ai_teste", "status": "queued", "priority": 3}).encode())
        if metodo == "DELETE":
            chamadas["delete"].append(req.full_url)
            return _Resp(b'{"ok": true}')
        assert req.full_url.endswith("/v1/ai/tasks/ai_teste")
        chamadas["get"] += 1
        item = fila.pop(0) if fila else {"task_id": "ai_teste", "status": "queued"}
        if isinstance(item, Exception):
            raise item
        return _Resp(json.dumps(item).encode())

    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(sdlc_parte.time, "sleep", lambda s: None)
    return chamadas


def test_pede_sem_bloquear_e_acompanha_ate_concluir(monkeypatch):
    c = _fila(monkeypatch, [
        {"task_id": "ai_teste", "status": "queued"},
        {"task_id": "ai_teste", "status": "running"},
        {"task_id": "ai_teste", "status": "completed", "response": "CODIGO"},
    ])
    assert sdlc_parte.pedir("m", "p", 0.2) == "CODIGO"
    assert c["post"][0]["wait"] is False
    assert c["post"][0]["category"] == "sdlc"
    assert c["get"] == 3 and c["delete"] == []


def test_prioridade_padrao_3_e_ajustavel_pelo_banco(monkeypatch):
    c = _fila(monkeypatch, [{"task_id": "ai_teste", "status": "completed", "response": "ok"}])
    sdlc_parte.pedir("m", "p", 0.2)
    assert c["post"][0]["priority"] == 3
    db.kv_set("ai_category_priorities", {"sdlc": 2, "videos": 0})
    c = _fila(monkeypatch, [{"task_id": "ai_teste", "status": "completed", "response": "ok"}])
    sdlc_parte.pedir("m", "p", 0.2)
    assert c["post"][0]["priority"] == 2


def test_passou_do_prazo_cancela_a_tarefa_e_levanta_infra(monkeypatch):
    monkeypatch.setattr(sdlc_parte, "PRAZO_FILA_S", 60)
    c = _fila(monkeypatch, [])                                   # fica "queued" para sempre
    with pytest.raises(sdlc.InfraFilaErro):
        sdlc_parte.pedir("m", "p", 0.2)
    assert len(c["delete"]) == 1 and c["delete"][0].endswith("/v1/ai/tasks/ai_teste")
    assert c["get"] <= 60 // 10 + 1


def test_tarefa_cancelada_pela_fila_e_infra(monkeypatch):
    _fila(monkeypatch, [{"task_id": "ai_teste", "status": "cancelled", "error": "Cérbero: tarefa zumbi"}])
    with pytest.raises(sdlc.InfraFilaErro, match="zumbi"):
        sdlc_parte.pedir("m", "p", 0.2)


def test_tarefa_que_falhou_sem_ser_infra_volta_como_texto(monkeypatch):
    _fila(monkeypatch, [{"task_id": "ai_teste", "status": "failed", "error": "modelo devolveu lixo"}])
    assert sdlc_parte.pedir("m", "p", 0.2) == "(a fila falhou: modelo devolveu lixo)"


def test_queda_passageira_ao_consultar_nao_abandona(monkeypatch):
    c = _fila(monkeypatch, [
        urllib.error.URLError("connection refused"),
        {"task_id": "ai_teste", "status": "completed", "response": "VOLTOU"},
    ])
    assert sdlc_parte.pedir("m", "p", 0.2) == "VOLTOU"
    assert c["delete"] == []


def test_resposta_direta_continua_valendo(monkeypatch):
    def abrir(req, timeout=None):
        return _Resp(json.dumps({"response": "direto"}).encode())
    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", abrir)
    assert sdlc_parte.pedir("m", "p", 0.2) == "direto"
