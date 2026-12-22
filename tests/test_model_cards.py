import json

import httpx
import pytest
from fastapi.testclient import TestClient

from gateway import ai_queue, model_cards

ADMIN = {"Authorization": "Bearer admin-test"}

MODELS = [
    {"name": "bom:3b", "size": 2 * 1024 ** 3, "digest": "d1",
     "details": {"family": "llama", "parameter_size": "3B", "quantization_level": "Q4_K_M"},
     "capabilities": ["completion"]},
    {"name": "ruim:1b", "size": 1 * 1024 ** 3, "digest": "d2",
     "details": {"family": "tiny", "parameter_size": "1B", "quantization_level": "Q4_0"},
     "capabilities": ["completion"]},
    {"name": "pensa:4b", "size": 3 * 1024 ** 3, "digest": "d3",
     "details": {"family": "qwen3"}, "capabilities": ["completion", "thinking"]},
    {"name": "nomic-embed-text:latest", "size": 300 * 1024 ** 2, "digest": "d4",
     "details": {"family": "nomic-bert"}, "capabilities": ["embedding"]},
    {"name": "qwen2.5:72b", "size": 40 * 1024 ** 3, "digest": "d5", "details": {}, "capabilities": ["completion"]},
]


def _certa(prompt: str) -> str:
    for (obst, frames, no_ar, certa) in model_cards.CASES:
        if model_cards._prompt((obst, frames, no_ar, certa)) == prompt:
            return certa
    raise AssertionError(prompt)


class FakeOllama:
    def __init__(self):
        self.chats = []
        self.carregado = []             # como no Ollama: entra ao usar, sai com keep_alive 0

    def __call__(self, req: httpx.Request):
        path = req.url.path
        body = json.loads(req.content or b"{}")
        if path == "/api/tags":
            return httpx.Response(200, json={"models": MODELS})
        if path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": n, "size_vram": int(2.5 * 1024 ** 3)} for n in self.carregado]})
        if path == "/api/show":
            return httpx.Response(200, json={"model_info": {"llama.context_length": 8192}})
        if path == "/api/generate":
            if body.get("keep_alive") == 0 and body["model"] in self.carregado:
                self.carregado.remove(body["model"])
            return httpx.Response(200, json={})
        if path == "/api/chat":
            self.chats.append(body)
            if body["model"] not in self.carregado:
                self.carregado.append(body["model"])
            prompt = body["messages"][-1]["content"]
            if body["model"] == "ruim:1b":
                content = "claro! eu pularia"
            else:
                content = json.dumps({"acao": _certa(prompt)})
            line = {"message": {"role": "assistant", "content": content}, "done": True, "eval_count": 8,
                    "eval_duration": 80_000_000, "total_duration": 600_000_000, "load_duration": 100_000_000}
            return httpx.Response(200, content=(json.dumps(line) + "\n").encode())
        return httpx.Response(404)


@pytest.fixture
def q():
    fake = FakeOllama()
    queue = ai_queue.AIQueue(ollama_url="http://ollama.test", start_worker=False)
    queue._http = httpx.Client(transport=httpx.MockTransport(fake))
    queue.fake = fake
    queue._start_worker()
    return queue


def test_parse_acao():
    assert model_cards.parse_acao('{"acao": "pular"}') == "pular"
    assert model_cards.parse_acao('{"acao": "voar"}') is None
    assert model_cards.parse_acao("pular") is None
    assert model_cards.parse_acao("") is None


def test_good_model_is_released_with_measured_facts(q):
    card = model_cards.measure("bom:3b", q)
    assert card["aptidao"] == "liberado" and card["motivo"] is None
    assert card["json_ok_rate"] == 1.0 and card["acerto_rate"] == 1.0
    assert card["determinismo"] is True
    assert card["latency_p50_s"] == 0.5 and card["tokens_por_s"] == 100.0
    assert card["family"] == "llama" and card["quant"] == "Q4_K_M" and card["tipo"] == "texto"
    assert card["context_max"] == 8192
    assert len(q.fake.chats) == len(model_cards.CASES) + model_cards.REPEATS
    chat = q.fake.chats[0]
    assert chat["format"] == model_cards.SCHEMA and chat["options"]["temperature"] == 0
    assert "think" not in chat
    assert model_cards.get("bom:3b")["aptidao"] == "liberado"


def test_broken_json_is_barred(q):
    card = model_cards.measure("ruim:1b", q)
    assert card["aptidao"] == "barrado" and "JSON válido em 0%" in card["motivo"]


def test_thinking_model_runs_with_think_false(q):
    model_cards.measure("pensa:4b", q)
    assert all(c.get("think") is False for c in q.fake.chats)


def test_embedding_and_heavy_skip_battery(q):
    emb = model_cards.measure("nomic-embed-text", q)
    heavy = model_cards.measure("qwen2.5:72b", q)
    assert emb["aptidao"] == "liberado" and emb["tipo"] == "embedding"
    assert heavy["aptidao"] == "barrado" and "não cabe" in heavy["motivo"]
    assert q.fake.chats == []


def test_not_installed_is_never_pulled(q):
    with pytest.raises(ValueError):
        model_cards.measure("nao-existe:7b", q)


def test_pending_and_filters(q):
    assert "bom:3b" in model_cards.pending(q)
    model_cards.measure("bom:3b", q)
    model_cards.measure("ruim:1b", q)
    assert "bom:3b" not in model_cards.pending(q)
    MODELS[0]["digest"] = "d1-novo"
    try:
        assert "bom:3b" in model_cards.pending(q)
    finally:
        MODELS[0]["digest"] = "d1"
    assert [c["model"] for c in model_cards.list_cards(aptidao="liberado")] == ["bom:3b"]
    assert model_cards.list_cards(family_not="llama")[0]["model"] == "ruim:1b"
    assert model_cards.list_cards(max_ram_gb=1.5)[0]["model"] == "ruim:1b"


def test_api(q, monkeypatch):
    from gateway import main
    monkeypatch.setattr(main, "_q", lambda: q)
    c = TestClient(main.app)
    assert c.get("/v1/ai/fichas").status_code == 401
    assert c.post("/v1/ai/fichas/medir", json={"model": "nao-existe"}, headers=ADMIN).status_code == 404
    model_cards.measure("bom:3b", q)
    r = c.get("/v1/ai/fichas", headers=ADMIN).json()
    assert [f["model"] for f in r["fichas"]] == ["bom:3b"] and r["versao_bateria"] == model_cards.BATTERY_VERSION
    assert c.get("/v1/ai/fichas/bom:3b", headers=ADMIN).json()["aptidao"] == "liberado"
    assert c.get("/v1/ai/fichas/outro:1b", headers=ADMIN).status_code == 404


def test_memory_denial_interrupts_without_card(q, monkeypatch):
    def deny(*a, **k):
        raise RuntimeError("memória do Mac insuficiente para bom:3b (livre 3 GB, precisa ~6 GB)")
    monkeypatch.setattr(q, "_execute", deny)
    with pytest.raises(model_cards.BatteryInterrupted):
        model_cards.measure("bom:3b", q)
    assert model_cards.get("bom:3b") is None and "bom:3b" in model_cards.pending(q)
    assert model_cards.running() == []


def test_time_waiting_in_queue_does_not_count(q, monkeypatch):
    q.pause()
    monkeypatch.setattr(model_cards, "QUEUE_MAX_WAIT_S", 1.5)
    with pytest.raises(model_cards.BatteryInterrupted, match="fila ocupada"):
        model_cards.measure("bom:3b", q)
    assert q.status()["waiting"] == 0          # a tarefa parada foi cancelada, não fica empilhada
    assert model_cards.get("bom:3b") is None
