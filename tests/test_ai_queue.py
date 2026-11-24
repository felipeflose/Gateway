import json
import threading
import time

import httpx
import pytest

from gateway import ai_queue, registry
from tests.conftest import manifest


class FakeOllama:
    def __init__(self, delay=0.0):
        self.calls = []
        self.delay = delay
        self.lock = threading.Lock()

    def __call__(self, req: httpx.Request):
        path = req.url.path
        body = json.loads(req.content or b"{}")
        with self.lock:
            self.calls.append((path, body))
        if path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen2.5:7b", "size": 4 * 1024 ** 3},
                                                        {"name": "nomic-embed-text:latest", "size": 1}]})
        if path == "/api/ps":
            return httpx.Response(200, json={"models": []})
        if path == "/api/show":
            return httpx.Response(200, json={"model_info": {"qwen2.context_length": 32768}})
        if path == "/api/generate":
            if "prompt" not in body:            # evict (keep_alive 0)
                return httpx.Response(200, json={})
            time.sleep(self.delay)
            return httpx.Response(200, json={"response": f"eco:{body['prompt'][:10]}", "eval_count": 3,
                                             "prompt_eval_count": 5})
        if path == "/api/chat":
            return httpx.Response(200, json={"message": {"role": "assistant", "content": "olá"}})
        if path == "/api/embed":
            return httpx.Response(200, json={"embeddings": [[0.1, 0.2]] * len(body["input"])})
        return httpx.Response(404)


def make_queue(fake, start=True):
    q = ai_queue.AIQueue(ollama_url="http://ollama.test", start_worker=False)
    q._http = httpx.Client(transport=httpx.MockTransport(fake))
    if start:
        q._start_worker()
    return q


def test_generate_runs_and_records_without_prompt_in_audit():
    from gateway import db
    fake = FakeOllama()
    q = make_queue(fake)
    app, _ = registry.register(manifest())
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "segredo do roteiro"})
    res = q.wait(t, 10)
    assert res["response"].startswith("eco:")
    assert t.status == "completed" and t.meta["eval_count"] == 3
    row = db.one("SELECT * FROM ai_tasks WHERE task_id=?", (t.task_id,))
    assert row["status"] == "completed" and row["prompt_chars"] == len("segredo do roteiro")
    for e in db.query("SELECT * FROM audit_events"):
        assert "segredo" not in json.dumps(e)


def test_model_not_in_manifest_denied_and_heavy_denied():
    q = make_queue(FakeOllama(), start=False)
    registry.register(manifest(ai={"providers": ["ollama"], "models": ["*"]}))
    registry.register(manifest("bb"))
    with pytest.raises(ai_queue.QueueDenied):
        q.submit(registry.get("bb"), kind="generate", model="llama3:8b", payload={"prompt": "x"})
    with pytest.raises(ai_queue.QueueDenied):
        q.submit(registry.get("demo"), kind="generate", model="qwen2.5:72b", payload={"prompt": "x"})


def test_provider_not_declared_denied():
    q = make_queue(FakeOllama(), start=False)
    registry.register(manifest(ai={"providers": ["gemini"], "models": ["*"]}))
    with pytest.raises(ai_queue.QueueDenied):
        q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "x"})


def test_priority_order_and_floor():
    q = make_queue(FakeOllama(), start=False)
    registry.register(manifest("lenta", ai={"providers": ["ollama"], "models": ["*"], "priority": 5}))
    registry.register(manifest("rapida", ai={"providers": ["ollama"], "models": ["*"], "priority": 1,
                                             "categories": {"videos": 1, "chat": 3}}))
    t_slow = q.submit(registry.get("lenta"), kind="generate", model="qwen2.5:7b", payload={"prompt": "a"},
                      priority=0)          # pede 0 mas o piso da app é 5
    assert t_slow.priority == 5
    t_chat = q.submit(registry.get("rapida"), kind="generate", model="qwen2.5:7b", payload={"prompt": "b"},
                      category="chat")
    t_vid = q.submit(registry.get("rapida"), kind="generate", model="qwen2.5:7b", payload={"prompt": "c"},
                     category="videos")
    assert (t_chat.priority, t_vid.priority) == (3, 1)
    order = [t.task_id for t in sorted(q._heap)]
    assert order == [t_vid.task_id, t_chat.task_id, t_slow.task_id]


def test_num_ctx_fit():
    assert ai_queue.fit_num_ctx("x" * 30000, 4096, 1000, "qwen2.5:7b") == 16384
    assert ai_queue.fit_num_ctx("curto", 4096, None) == 4096
    assert ai_queue.fit_num_ctx("x" * 30000, 4096, 1000, "qwen", ctx_max=8192) == 8192


def test_pause_holds_and_resume_runs():
    fake = FakeOllama()
    q = make_queue(fake)
    registry.register(manifest())
    q.pause()
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "p"})
    time.sleep(0.5)
    assert t.status == "queued" and t.queued_while_held
    q.resume()
    q.wait(t, 10)
    assert t.status == "completed"


def test_cancel_and_embed_and_chat():
    q = make_queue(FakeOllama())
    registry.register(manifest())
    q.pause()
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "p"})
    assert q.cancel(t.task_id, by_app="outra") is False
    assert q.cancel(t.task_id, by_app="demo") is True
    q.resume()
    e = q.submit(registry.get("demo"), kind="embed", model="nomic-embed-text", payload={"input": ["a", "b"]})
    assert q.wait(e, 10) == [[0.1, 0.2], [0.1, 0.2]]
    c = q.submit(registry.get("demo"), kind="chat", model="qwen2.5:7b",
                 payload={"messages": [{"role": "user", "content": "oi"}]})
    assert q.wait(c, 10)["message"]["content"] == "olá"


def test_pins_protect_from_delete():
    q = make_queue(FakeOllama(), start=False)
    q.pin("falador", "qwen2.5:7b", "juri residente")
    ok, why = q.delete_model("qwen2.5:7b")
    assert not ok and "falador" in why


def test_external_permit_and_usage():
    from gateway import db
    q = make_queue(FakeOllama(), start=False)
    registry.register(manifest(ai={"providers": ["gemini"], "models": ["gemini-2.5-flash"], "max_calls_per_min": 1}))
    p = q.permit(registry.get("demo"), "gemini", "gemini-2.5-flash")
    assert q.usage(registry.get("demo"), p["permit_id"], 100, 50, 0.001)
    with pytest.raises(ai_queue.QueueDenied):
        q.permit(registry.get("demo"), "gemini", "gemini-2.5-flash")          # limite 1/min
    assert db.one("SELECT output_tokens FROM ai_usage")["output_tokens"] == 50


def test_single_worker_no_parallel_calls():
    fake = FakeOllama(delay=0.2)
    q = make_queue(fake)
    registry.register(manifest())
    active = []
    orig = q._execute

    def spy(t, m):
        active.append(1)
        assert len(active) == 1, "duas inferências ao mesmo tempo"
        try:
            return orig(t, m)
        finally:
            active.pop()

    q._execute = spy
    ts = [q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": str(i)})
          for i in range(4)]
    for t in ts:
        q.wait(t, 20)


def test_switch_only_evicts_own_models_when_not_exclusive():
    class F(FakeOllama):
        def __call__(self, req):
            if req.url.path == "/api/ps":
                return httpx.Response(200, json={"models": [{"name": "phi4:14b"}, {"name": "qwen2.5:7b"}]})
            return super().__call__(req)
    fake = F()
    q = make_queue(fake)
    q.evict_after_task = False
    registry.register(manifest(ai={"providers": ["ollama"], "models": ["*"]}))
    a = registry.get("demo")
    q.wait(q.submit(a, kind="generate", model="qwen2.5:7b", payload={"prompt": "1"}), 10)
    q.wait(q.submit(a, kind="embed", model="nomic-embed-text", payload={"input": ["x"]}), 10)
    evicted = [b["model"] for p, b in fake.calls if p == "/api/generate" and b.get("keep_alive") == 0]
    assert "qwen2.5:7b" in evicted and "phi4:14b" not in evicted      # phi4 é de outra fila
