from gateway import ai_queue


def test_fila_entrega_a_lei_ao_agente(monkeypatch):
    monkeypatch.setattr(ai_queue.nvidia_api, "eh_remoto", lambda m: True)
    q = object.__new__(ai_queue.AIQueue)
    q._submit_expresso = lambda app, **kw: kw["payload"]
    app = {"name": "admin", "manifest": {}}
    r = q.submit(app, kind="generate", model="x", payload={"prompt": "faça"}, category="atlas")
    assert r["prompt"].startswith("LEI DOS AMBIENTES") and r["prompt"].endswith("faça")
    r = q.submit(app, kind="generate", model="x", payload={"prompt": "faça"}, category="sdlc")
    assert r == {"prompt": "faça"}
