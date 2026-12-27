import json
import threading
import time

import httpx
import pytest

from gateway import ai_queue, registry
from tests.conftest import manifest, pais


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
    pais(apps=["falador"])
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


class OllamaDeVerdade(FakeOllama):
    """Modelo entra na memória ao gerar e sai com keep_alive 0; guarda o máximo que ficou junto."""
    def __init__(self, dentro=(), teimosos=()):
        super().__init__()
        self.dentro, self.teimosos, self.juntos = list(dentro), set(teimosos), 0

    def __call__(self, req):
        body = json.loads(req.content or b"{}")
        if req.url.path == "/api/ps":
            return httpx.Response(200, json={"models": [{"name": n} for n in self.dentro]})
        if req.url.path == "/api/generate" and body.get("keep_alive") == 0:
            if body["model"] in self.dentro and body["model"] not in self.teimosos:
                self.dentro.remove(body["model"])
        elif req.url.path in ("/api/generate", "/api/chat", "/api/embed"):
            if body["model"] not in self.dentro:
                self.dentro.append(body["model"])
            self.juntos = max(self.juntos, len(self.dentro))
        return super().__call__(req)


def test_um_modelo_por_vez_ate_o_que_a_fila_nao_carregou():
    from gateway import db
    fake = OllamaDeVerdade(dentro=["phi4:14b"])            # alguém de fora deixou o phi4 na memória
    q = make_queue(fake)
    q.evict_after_task = False
    registry.register(manifest(ai={"providers": ["ollama"], "models": ["*"]}))
    a = registry.get("demo")
    q.wait(q.submit(a, kind="generate", model="qwen2.5:7b", payload={"prompt": "1"}), 10)
    q.wait(q.submit(a, kind="embed", model="nomic-embed-text", payload={"input": ["x"]}), 10)
    assert fake.juntos == 1
    r = db.one("SELECT error FROM audit_events WHERE action='um_modelo_por_vez' ORDER BY id LIMIT 1")
    assert "phi4:14b" in r["error"]


def test_se_o_outro_modelo_nao_sai_a_tarefa_espera_e_nao_passa(monkeypatch):
    from gateway import db
    monkeypatch.setattr(ai_queue.AIQueue, "SOZINHO_ESPERA_S", 0.1)
    fake = OllamaDeVerdade(dentro=["phi4:14b"], teimosos=["phi4:14b"])
    q = make_queue(fake)
    registry.register(manifest(ai={"providers": ["ollama"], "models": ["*"]}))
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "1"})
    for _ in range(60):
        if t.blocked_reason:
            break
        time.sleep(0.05)
    assert t.status == "queued" and t.blocked_reason == "waiting_memory" and fake.juntos == 0
    assert db.one("SELECT 1 AS x FROM audit_events WHERE action='segundo_modelo_barrado'")
    fake.teimosos.clear()                                  # saiu: a tarefa anda sozinha
    t.meta["mem_retry_at"] = 0
    monkeypatch.setattr(ai_queue.macmem, "estado", lambda max_age_s=0: {"nivel": 1, "nome": "x", "livre_gb": 9.0, "swap_gb": 1.0, "wired_gb": 2.0, "total_gb": 16.0})
    q.wait(t, 15)
    assert fake.juntos == 1


def test_ollama_mudo_nao_conta_como_memoria_vazia(monkeypatch):
    monkeypatch.setattr(ai_queue.AIQueue, "SOZINHO_ESPERA_S", 0.0)
    q = make_queue(FakeOllama(), start=False)
    t = ai_queue.Task(priority=4, seq=1, task_id="t_mudo", app="admin", category="sdlc", title="", model="a:7b", kind="generate")

    def falha(erro):
        def f(req):
            raise erro
        return httpx.Client(transport=httpx.MockTransport(f))
    q._http = falha(httpx.ReadTimeout("x"))
    assert q._deixar_sozinho(t, "a:7b") is False
    q._http = falha(httpx.ConnectError("x"))               # Ollama desligado: não há modelo; o erro de sempre aparece depois
    assert q._deixar_sozinho(t, "a:7b") is True


def test_inferir_acao_titulos_reais_e_overrides():
    f = ai_queue.inferir_acao
    assert f("generate", "videos", "⚖️ [Júri P0] Juiz Editorial Único (phi4:14b) - Tentativa 1") == "julgar"
    assert f("generate", "videos", "Roteiro Vídeo Aula (Café com IA) - Tentativa 1") == "escrever"
    assert f("generate", "general", "Roteirista • Diagnóstico (2 gap(s))") == "diagnosticar"
    assert f("generate", "copa_redatores", "Vestibular Redator (NÍVEL 1)") == "fazer_prova"
    assert f("generate", "general", "Redigir a fala da Fila em linguagem natural (voz do negociador)") == "narrar"
    assert f("generate", "videos", "🎬 [Diretor] Escolha da animação") == "dirigir"
    assert f("generate", "general", "Ocioso: jogar um Indie Game") == "jogar"
    assert f("embed", "chat", "RAG (Embeddings): Consulta semântica") == "vetorizar"
    assert f("generate", "x", "algo sem pista") == "pensar"
    assert f("chat", "x", "algo sem pista") == "conversar"
    assert f("generate", "videos", "Roteiro", explicita="julgar") == "julgar"          # app manda
    assert f("generate", "minha_cat", "qualquer", mapa={"minha_cat": "traduzir"}) == "traduzir"  # manifesto


def test_inferir_acao_programar():
    """09/12/2026: tarefa de código aparece no painel programando num PC, com o código de verdade na tela."""
    f = ai_queue.inferir_acao
    assert f("generate", "sdlc", "bootstrap esteira sdlc") == "programar"
    assert f("generate", "general", "Refatorar o módulo de pagamentos") == "programar"
    assert f("generate", "general", "Corrigir bug no parser") == "programar"
    assert f("generate", "x", "algo sem pista", model="qwen2.5-coder:7b") == "programar"   # modelo de código, sem outra pista
    assert f("generate", "investigador", "Investigar o vídeo", model="qwen2.5-coder:7b") == "analisar"  # pista do título vence
    assert f("generate", "x", "algo sem pista", model="qwen2.5:7b") == "pensar"


def test_acao_vai_para_a_tarefa_e_auditoria():
    from gateway import db
    q = make_queue(FakeOllama())
    registry.register(manifest(ai={"providers": ["ollama"], "models": ["*"]}))
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "x"},
                 category="videos", title="Roteiro do episódio 3")
    assert t.public()["acao"] == "escrever"
    q.wait(t, 10)
    kinds = [e["kind"] for e in db.query("SELECT kind FROM audit_events WHERE module='ai'")]
    assert "videos:escrever" in kinds


class FakeStream(FakeOllama):
    """Ollama que responde em NDJSON (vários pedaços), como o real com stream=true."""
    def __call__(self, req):
        body = json.loads(req.content or b"{}")
        if req.url.path == "/api/generate" and body.get("stream") and "prompt" in body:
            linhas = [{"response": p, "done": False} for p in ["Era ", "uma ", "vez"]] + \
                     [{"response": "", "done": True, "eval_count": 3, "prompt_eval_count": 7, "total_duration": 1}]
            return httpx.Response(200, content="\n".join(json.dumps(l) for l in linhas).encode())
        if req.url.path == "/api/chat" and body.get("stream"):
            linhas = [{"message": {"role": "assistant", "content": c}, "done": False} for c in ["Olá", ", tudo", " bem?"]] + \
                     [{"message": {"role": "assistant", "content": ""}, "done": True, "eval_count": 3}]
            return httpx.Response(200, content="\n".join(json.dumps(l) for l in linhas).encode())
        return super().__call__(req)


def test_streaming_monta_a_mesma_resposta_e_limpa_ao_vivo():
    q = make_queue(FakeStream())
    registry.register(manifest())
    g = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "x"})
    r = q.wait(g, 10)
    assert r["response"] == "Era uma vez" and r["eval_count"] == 3 and r["done"] is True
    c = q.submit(registry.get("demo"), kind="chat", model="qwen2.5:7b", payload={"messages": [{"role": "user", "content": "oi"}]})
    rc = q.wait(c, 10)
    assert rc["message"] == {"role": "assistant", "content": "Olá, tudo bem?"}
    time.sleep(0.2)
    assert q.ao_vivo() is None          # nada fica guardado depois que termina


def test_ao_vivo_mostra_o_fim_do_texto_durante_a_geracao():
    q = make_queue(FakeStream(), start=False)
    registry.register(manifest())
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "x"})
    q._active = t
    q._stream(t, "/api/generate", {"model": "qwen2.5:7b", "prompt": "x", "stream": True}, "qwen2.5:7b")
    av = q.ao_vivo()
    assert av["tail"] == "Era uma vez" and av["task_id"] == t.task_id


def test_transcribe_roda_no_whisper_sem_tocar_no_ollama(monkeypatch):
    from gateway import whisper
    chamado = {}

    def falso(model, payload):
        chamado.update(model=model, **payload)
        return {"text": "olá mundo", "language": "pt", "segments": [{"start": 0, "end": 1, "text": "olá mundo"}]}

    monkeypatch.setattr(whisper, "transcrever", falso)
    fake = FakeOllama()
    q = make_queue(fake)
    m = manifest()
    m["ai"]["providers"] = ["ollama", "whisper"]
    m["ai"]["models"] = ["qwen2.5:7b", "whisper-large-v3-turbo"]
    registry.register(m)
    t = q.submit(registry.get("demo"), kind="transcribe", model="whisper-large-v3-turbo",
                 payload={"file_path": "/tmp/x.mp4", "language": "pt"})
    res = q.wait(t, 10)
    assert res["text"] == "olá mundo" and t.status == "completed"
    assert chamado == {"model": "whisper-large-v3-turbo", "file_path": "/tmp/x.mp4", "language": "pt"}
    assert not any(p in ("/api/pull", "/api/generate") for p, _ in fake.calls)  # não pede modelo ao Ollama


def test_transcribe_exige_provedor_whisper():
    q = make_queue(FakeOllama(), start=False)
    registry.register(manifest())
    with pytest.raises(ai_queue.QueueDenied):
        q.submit(registry.get("demo"), kind="transcribe", model="whisper-large-v3-turbo", payload={"file_path": "/x"})


def test_guardiao_de_memoria_bloqueia_quando_nao_cabe(monkeypatch):
    """Novo comportamento: não falha, bloqueia a tarefa com blocked_reason=waiting_memory."""
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (False, {"livre_gb": 0.5, "nome": "crítico", "nivel": 4, "total_gb": 16.0}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": 0.5, "nome": "crítico", "nivel": 4, "total_gb": 16.0})
    fake = FakeOllama()
    q = make_queue(fake)
    q.GUARDA_ESPERA_S = 0
    registry.register(manifest())
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    # Dá tempo ao worker processar e bloquear a tarefa
    time.sleep(0.5)
    # A tarefa não falha, é bloqueada na fila
    assert t.status == "queued"
    assert t.blocked_reason == "waiting_memory"
    assert t.mem_wait_start is not None
    # Não chegou a chamar o Ollama
    assert not any(p == "/api/generate" and "prompt" in b for p, b in fake.calls)
    # Métrica mem_estado mostra fila_bloqueada = 1
    mem = q.mem_estado()
    assert mem["fila_bloqueada"] == 1


def test_guardiao_reduz_num_ctx_sob_pressao(monkeypatch):
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (True, {"livre_gb": 8, "nome": "aviso", "nivel": 2}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": 8, "nome": "aviso", "nivel": 2})
    fake = FakeOllama()
    q = make_queue(fake)
    registry.register(manifest())
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b",
                 payload={"prompt": "oi", "options": {"num_ctx": 16384}})
    q.wait(t, 10)
    gen = [b for p, b in fake.calls if p == "/api/generate" and "prompt" in b][0]
    assert gen["options"]["num_ctx"] == 8192


def test_guardiao_deixa_passar_com_pressao_normal(monkeypatch):
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (False, {"livre_gb": 4, "nome": "normal", "nivel": 1}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": 4, "nome": "normal", "nivel": 1})
    fake = FakeOllama()
    q = make_queue(fake)
    registry.register(manifest())
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    assert q.wait(t, 10)["response"].startswith("eco:")


def test_pressao_normal_com_quase_nada_livre_bloqueia(monkeypatch):
    """26/11: a pressão 'normal' piscou com 0.9 GB livres. Novo comportamento: bloqueia em vez de falhar."""
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (False, {"livre_gb": 0.9, "nome": "normal", "nivel": 1, "total_gb": 16.0}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": 0.9, "nome": "normal", "nivel": 1, "total_gb": 16.0})
    fake = FakeOllama()
    q = make_queue(fake)
    q.GUARDA_ESPERA_S = 0
    registry.register(manifest())
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    # Dá tempo ao worker processar e bloquear a tarefa
    time.sleep(0.5)
    # Novo comportamento: bloqueia na fila
    assert t.status == "queued"
    assert t.blocked_reason == "waiting_memory"
    assert not any(p == "/api/generate" and "prompt" in b for p, b in fake.calls)


def test_reserva_de_memoria_segura_modelo_que_nao_cabe(monkeypatch):
    import threading, time as _t
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    livre = {"gb": 1.0}
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (livre["gb"] >= precisa, {"livre_gb": livre["gb"], "nome": "normal", "nivel": 1}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": livre["gb"], "nome": "normal", "nivel": 1})
    fake = FakeOllama()
    q = make_queue(fake)
    registry.register(manifest())
    r = q.reservar_memoria("falador", 10, "lip-sync")
    assert r["ok"]
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    _t.sleep(4)
    assert t.status == "running" and t.meta.get("memoria") == "esperando reserva de memória"
    assert not any(p == "/api/generate" and "prompt" in b for p, b in fake.calls)
    livre["gb"] = 12.0
    q.liberar_memoria(r["id"])
    assert q.wait(t, 15)["response"].startswith("eco:")
    assert q.status()["reservas_memoria"] == []


def test_reserva_espera_a_tarefa_atual_e_segura_as_proximas(monkeypatch):
    fake = FakeOllama()
    q = make_queue(fake)
    q.pause()
    registry.register(manifest())
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    q._reservas_pendentes = 1
    q.resume()
    import time as _t
    _t.sleep(2.5)
    assert t.status == "queued"          # alguém esperando reserva: a fila não começa tarefa nova
    q._reservas_pendentes = 0
    with q._cond:
        q._cond.notify_all()
    assert q.wait(t, 10)["response"].startswith("eco:")


def test_respiro_depois_da_reserva_espera_a_memoria_voltar(monkeypatch):
    import time as _t
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    livre = {"gb": 1.0}
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (livre["gb"] >= precisa, {"livre_gb": livre["gb"], "nome": "normal", "nivel": 1}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": livre["gb"], "nome": "normal", "nivel": 1})
    fake = FakeOllama()
    q = make_queue(fake)
    registry.register(manifest())
    r = q.reservar_memoria("falador", 10, "lip-sync")
    q.liberar_memoria(r["id"])
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "oi"})
    _t.sleep(3)
    assert t.meta.get("memoria") == "respiro depois da reserva"
    livre["gb"] = 12.0
    assert q.wait(t, 15)["response"].startswith("eco:")


def test_modelo_grande_tem_contexto_limitado_para_caber_na_gpu(monkeypatch):
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (True, {"livre_gb": 14, "nome": "normal", "nivel": 1}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": 14, "nome": "normal", "nivel": 1})
    fake = FakeOllama()
    q = make_queue(fake)
    monkeypatch.setattr(q, "installed_models", lambda: [{"name": "qwen2.5:7b", "size_gb": 9.1}])
    registry.register(manifest())
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b",
                 payload={"prompt": "oi", "options": {"num_ctx": 16384}})
    q.wait(t, 10)
    gen = [b for p, b in fake.calls if p == "/api/generate" and "prompt" in b][0]
    assert gen["options"]["num_ctx"] == 4096
    assert ai_queue.AIQueue.teto_ctx(4.7) is None and ai_queue.AIQueue.teto_ctx(6.5) == 8192


def test_app_nao_apaga_modelo_de_outra_app():
    from gateway import db
    q = make_queue(FakeOllama(), start=False)
    registry.register(manifest("investiga", ai={"providers": ["ollama"], "models": ["mistral:7b"]}))
    registry.register(manifest("copa", ai={"providers": ["ollama"], "models": ["*"]}))
    ok, why = q.delete_model("mistral:7b", app="copa")   # phi4:14b virou core (13/12): usa outro modelo
    assert not ok and "investiga" in why
    pais(apps=["investiga"], modelos=["gemma2:9b"])
    db.execute("INSERT INTO ai_tasks(task_id, app, model, created_at) VALUES('u1','investiga','gemma2:9b',?)",
               (time.time() - 3600,))
    ok, why = q.delete_model("gemma2:9b", app="copa")
    assert not ok and "usado por 'investiga'" in why
    assert q.usado_por_outra_app("sobra:8b", "copa") is None          # sobra de prova da própria app: pode apagar


def test_download_que_nao_tem_como_dar_certo_nao_e_tentado_de_novo(monkeypatch):
    """bonsai-2:2b: 46 falhas numa semana (412, pede Ollama mais novo), e cada uma chamava a faxina do SSD antes.
    "Só pode pedir os que pode rodar" (Felipe, 28/11/2026): a fila recusa na entrada e informa a lista."""
    from gateway import disco, registry
    from gateway import main
    from fastapi.testclient import TestClient
    faxinas = []
    monkeypatch.setattr(disco, "garantir_download", lambda *a, **k: faxinas.append(a) or {"ok": True, "livre_gb": 100.0})
    monkeypatch.setattr(ai_queue, "_versao_cache", {})
    monkeypatch.setattr(ai_queue.shutil, "disk_usage", lambda p: type("U", (), {"free": 100 * 1024 ** 3})())
    from gateway import hestia
    monkeypatch.setattr(hestia, "espaco_modelos_ollama", lambda: {"externo": False})   # não depende do /Volumes real

    class Pull(FakeOllama):
        def __call__(self, req):
            if req.url.path == "/api/version":
                return httpx.Response(200, json={"version": "0.21.2"})
            if req.url.path == "/api/pull":
                self.calls.append(("/api/pull", {}))
                msg = "pull model manifest: 412: The model you are attempting to pull requires a newer version of Ollama."
                return httpx.Response(200, content=(json.dumps({"error": msg}) + "\n").encode())
            return super().__call__(req)

    fake = Pull()
    q = make_queue(fake, start=False)
    ok, why = q.pull("bonsai-2:2b")
    assert not ok and "newer version" in why and len(faxinas) == 1
    ok, why = q.pull("bonsai-2:2b")
    assert not ok and "não roda neste Mac" in why
    assert len(faxinas) == 1 and sum(p == "/api/pull" for p, _ in fake.calls) == 1   # nem faxina nem Ollama

    # a fila recusa o pedido na entrada, antes de enfileirar
    registry.register(manifest(ai={"providers": ["ollama"], "models": ["*"]}))
    with pytest.raises(ai_queue.QueueDenied, match="não roda neste Mac"):
        q.submit(registry.get("demo"), kind="generate", model="bonsai-2:2b", payload={"prompt": "x"})

    # e a lista fica disponível para as apps
    monkeypatch.setattr(ai_queue, "_queue", q)
    r = TestClient(main.app).get("/v1/ai/nao-rodam", headers={"Authorization": "Bearer admin-test"}).json()
    assert r["ollama"] == "0.21.2" and r["modelos"]["bonsai-2:2b"]["precisa_ollama_novo"] is True

    # Ollama atualizado: o modelo volta a poder ser tentado
    assert "bonsai-2:2b" not in ai_queue.nao_rodam("0.30.0")


def test_falha_de_rede_no_download_pode_ser_tentada_de_novo(monkeypatch):
    from gateway import disco
    monkeypatch.setattr(disco, "garantir_download", lambda *a, **k: {})
    monkeypatch.setattr(ai_queue, "_versao_cache", {"ts": 9e18, "v": "0.21.2"})

    def caiu(req):
        raise httpx.ConnectError("getaddrinfo ENOTFOUND registry.ollama.ai")

    q = make_queue(caiu, start=False)
    assert q.pull("phi3:mini")[0] is False
    assert "phi3:mini" not in ai_queue.nao_rodam()


def test_falha_de_rede_com_404_no_link_nao_marca_o_modelo(monkeypatch):
    """01/12/2026: 'max retries exceeded: Get https://...r2.cloudflarestorage.com/...?X-Amz-Signature=...' com
    '404'/'412' no meio da assinatura marcou o qwen2.5vl:7b como 'não roda', e ele roda."""
    erro = ("max retries exceeded: Get \"https://dd20bb.r2.cloudflarestorage.com/ollama/docker/registry/v2/blobs/"
            "sha256/a9/a99b7f/data?X-Amz-Signature=8a404c1f412e\": net/http: TLS handshake timeout")
    ai_queue._lembrar_recusa("qwen2.5vl:7b", erro, "0.40.18")
    assert "qwen2.5vl:7b" not in ai_queue.nao_rodam()
    # o que é recusa de verdade continua marcando
    ai_queue._lembrar_recusa("bonsai-2:2b", "pull model manifest: 412: requires a newer version of Ollama", "0.40.18")
    ai_queue._lembrar_recusa("nada:1b", "pull model manifest: file does not exist", "0.40.18")
    assert {"bonsai-2:2b", "nada:1b"} <= set(ai_queue.nao_rodam())


def _fila_grande(monkeypatch, ctx_max=32768):
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (True, {"livre_gb": 14, "nome": "normal", "nivel": 1}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": 14, "nome": "normal", "nivel": 1})
    fake = FakeOllama()
    q = make_queue(fake)
    monkeypatch.setattr(q, "installed_models", lambda: [{"name": "qwen2.5:7b", "size_gb": 9.1}])
    monkeypatch.setattr(q, "model_context_max", lambda m: ctx_max)
    registry.register(manifest())
    return q, fake


def test_teto_do_modelo_grande_nao_corta_o_texto(monkeypatch):
    """30/11/2026: o teto de 4096 cortava o PDF do roteiro (19 mil caracteres) e o phi4 inventava o assunto."""
    q, fake = _fila_grande(monkeypatch)
    texto = "palavra " * 2400                    # ~19 mil caracteres: precisa de ~9 mil tokens com a resposta
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b",
                 payload={"prompt": texto[:15000], "options": {"num_ctx": 8192, "num_predict": 1800}})
    q.wait(t, 10)
    gen = [b for p, b in fake.calls if p == "/api/generate" and "prompt" in b][0]
    assert gen["options"]["num_ctx"] == 8192                 # sobe até caber, não corta para 4096


def test_modelo_grande_recusa_o_que_nao_cabe_na_gpu(monkeypatch):
    q, fake = _fila_grande(monkeypatch)
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b",
                 payload={"prompt": "x" * 40000, "options": {"num_ctx": 8192, "num_predict": 1800}})
    with pytest.raises(Exception, match="não cabe"):
        q.wait(t, 10)
    assert not [b for p, b in fake.calls if p == "/api/generate" and "prompt" in b]     # nem chegou ao Ollama


def test_recusa_na_entrada_o_que_passa_do_maximo_do_modelo(monkeypatch):
    """gemma2 aceita 8192 tokens; pedido maior era cortado em silêncio pelo Ollama."""
    q, fake = _fila_grande(monkeypatch, ctx_max=8192)
    with pytest.raises(ai_queue.PedidoGrandeDemais, match="8192"):
        q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b",
                 payload={"prompt": "x" * 24000, "options": {"num_ctx": 8192, "num_predict": 1800}})


def test_pedido_que_encheu_o_contexto_falha_em_vez_de_virar_resposta_cortada(monkeypatch):
    """01/12/2026: 16 mil caracteres de newsletter viraram 8.081 tokens num contexto de 8.192; o gemma2 respondeu 111
    tokens de JSON cortado e o Falador achou que era um roteiro vazio."""
    class Cheio(FakeOllama):
        def __call__(self, req):
            if req.url.path == "/api/generate" and "prompt" in json.loads(req.content or b"{}"):
                return httpx.Response(200, json={"response": '{"title": "', "prompt_eval_count": 8081, "eval_count": 111,
                                                 "done": True})
            return super().__call__(req)

    fake = Cheio()
    q = make_queue(fake)
    registry.register(manifest())
    t = q.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b",
                 payload={"prompt": "curto", "options": {"num_ctx": 8192}})
    with pytest.raises(Exception, match="encheu o contexto"):
        q.wait(t, 10)


def test_reinicio_fecha_tarefas_orfas_no_banco():
    """02/12/2026: cada reinício deixava tarefas 'queued/running' para sempre no banco (58 fantasmas na fila)."""
    from gateway import db
    pais(apps=["demo"], modelos=["m"])
    for i, st in enumerate(("queued", "running", "completed")):
        db.execute("INSERT INTO ai_tasks(task_id,app,model,status,created_at) VALUES (?,?,?,?,?)",
                   (f"orfa{i}", "demo", "m", st, time.time()))
    make_queue(FakeOllama(), start=False)
    st = {r["task_id"]: (r["status"], r["error"]) for r in db.query("SELECT task_id, status, error FROM ai_tasks")}
    assert st["orfa0"][0] == st["orfa1"][0] == "failed" and "reiniciado" in st["orfa0"][1]
    assert st["orfa2"] == ("completed", None)


def test_fila_mora_no_banco_e_volta_depois_do_reinicio():
    """02/12/2026 (Felipe: "qualquer coisa tem que ser registrada no banco"; "a fila não para"): o pedido inteiro e o
    resultado ficam no banco; o Gateway que reinicia com tarefa na fila retoma ela e entrega o resultado por id."""
    from gateway import db
    registry.register(manifest())
    q1 = make_queue(FakeOllama(), start=False)         # sem worker: o pedido fica na fila quando o Gateway "cai"
    t = q1.submit(registry.get("demo"), kind="generate", model="qwen2.5:7b", payload={"prompt": "roteiro do vídeo"},
                  title="roteiro")
    io = db.one("SELECT payload FROM ai_task_io WHERE task_id=?", (t.task_id,))
    assert json.loads(io["payload"])["prompt"] == "roteiro do vídeo"

    q2 = make_queue(FakeOllama())                       # "reiniciou": a fila nova lê o banco
    t2 = q2.get(t.task_id)
    assert t2 is not None and t2.meta.get("retomada")
    assert q2.wait(t2, 10)["response"].startswith("eco:")

    del q2._tasks[t.task_id]                            # saiu da memória: o banco ainda tem tudo
    salvo = q2.carregar(t.task_id)
    assert salvo.status == "completed" and salvo.result["response"].startswith("eco:")
    assert salvo.payload["prompt"] == "roteiro do vídeo" and salvo.title == "roteiro"


def test_api_pede_sem_esperar_e_pega_por_id_mesmo_depois_do_reinicio(monkeypatch):
    """O cliente pede com wait=false e acompanha por GET /v1/ai/tasks/{id}: sobrevive ao reinício do Gateway, e o
    mesmo client_ref não vira dois pedidos."""
    from fastapi.testclient import TestClient
    from gateway import main
    _, token = registry.register(manifest())
    h = {"Authorization": f"Bearer {token}"}
    monkeypatch.setattr(ai_queue, "_queue", make_queue(FakeOllama(), start=False))   # Gateway "trava" antes de rodar
    c = TestClient(main.app)
    body = {"model": "qwen2.5:7b", "prompt": "resuma isto", "wait": False, "client_ref": "r1"}
    a = c.post("/v1/ai/generate", json=body, headers=h).json()
    b = c.post("/v1/ai/generate", json=body, headers=h).json()
    assert a["task_id"] == b["task_id"] and b["duplicate"]
    monkeypatch.setattr(ai_queue, "_queue", make_queue(FakeOllama()))                # "reiniciou"
    for _ in range(100):
        t = c.get(f"/v1/ai/tasks/{a['task_id']}", headers=h).json()
        if t["status"] == "completed":
            break
        time.sleep(0.05)
    assert t["status"] == "completed" and t["response"].startswith("eco:")


def test_dois_downloads_ao_mesmo_tempo_nao_quebram(monkeypatch):
    """03/12/2026: o pull do Falador terminou, zerou o progresso e o do gemma2 quebrou ('NoneType'... 'update')."""
    from gateway import disco
    monkeypatch.setattr(disco, "garantir_download", lambda *a, **k: {"ok": True, "livre_gb": 100.0})
    monkeypatch.setattr(ai_queue, "_versao_cache", {})
    monkeypatch.setattr(ai_queue.shutil, "disk_usage", lambda p: type("U", (), {"free": 100 * 1024 ** 3})())
    from gateway import hestia
    monkeypatch.setattr(hestia, "espaco_modelos_ollama", lambda: {"externo": False})   # não depende do /Volumes real

    class Pull(FakeOllama):
        def __call__(self, req):
            if req.url.path == "/api/version":
                return httpx.Response(200, json={"version": "0.21.2"})
            if req.url.path == "/api/pull":
                q._baixando = None          # o outro download acabou bem agora
                linhas = [{"status": "pulling", "total": 100, "completed": 50}, {"status": "success"}]
                return httpx.Response(200, content="".join(json.dumps(x) + "\n" for x in linhas).encode())
            return super().__call__(req)

    q = make_queue(Pull(), start=False)
    assert q.pull("gemma2:9b") == (True, "")


def test_nenhum_modelo_fica_na_memoria_depois_de_usado():
    """Felipe, 03/12/2026: nem o de embedding fica carregado; só fica se a próxima tarefa é do mesmo modelo."""
    fake = FakeOllama()
    q = make_queue(fake, start=False)
    registry.register(manifest())
    app = registry.get("demo")
    e = q.submit(app, kind="embed", model="nomic-embed-text", payload={"input": ["a"]})
    q._start_worker()
    assert q.wait(e, 10)
    deadline = time.time() + 5
    while time.time() < deadline and not any(p == "/api/generate" and b.get("keep_alive") == 0 and "nomic" in b["model"]
                                             for p, b in fake.calls):
        time.sleep(0.05)
    assert any(p == "/api/generate" and b.get("keep_alive") == 0 and "nomic" in b["model"] for p, b in fake.calls)
    while time.time() < deadline and not e.meta.get("lifecycle_action"):
        time.sleep(0.05)
    assert e.meta.get("lifecycle_action") == "ejetado"

    q.pause()
    a1 = q.submit(app, kind="generate", model="qwen2.5:7b", payload={"prompt": "1"})
    a2 = q.submit(app, kind="generate", model="qwen2.5:7b", payload={"prompt": "2"})
    q.resume()
    assert q.wait(a1, 10) and q.wait(a2, 10)
    time.sleep(0.3)
    assert a1.meta.get("lifecycle_action") == "mantido (a próxima tarefa usa o mesmo modelo)"
    assert a2.meta.get("lifecycle_action") == "ejetado"


def test_modelo_sai_do_disco_depois_de_usado_sem_150_gb_livres(monkeypatch):
    """Felipe, 03/12/2026: "só vamos manter modelos se tivermos 150 GB livres"."""
    from gateway import disco
    fake = FakeOllama()
    q = make_queue(fake, start=False)
    apagados = []
    monkeypatch.setattr(q, "delete_model", lambda m, exclude_task=None, app=None, forcar=False:
                        apagados.append((m, forcar)) or (True, ""))
    registry.register(manifest())
    app = registry.get("demo")
    monkeypatch.setattr(disco, "MANTER_MODELOS_GB", 150.0)
    monkeypatch.setattr(disco, "livre_gb", lambda: 23.0)
    monkeypatch.setattr(disco, "producao", lambda q=None: {})     # aqui o modelo é de garimpo/teste
    q.pause()
    a1 = q.submit(app, kind="generate", model="qwen2.5:7b", payload={"prompt": "1"})
    a2 = q.submit(app, kind="generate", model="qwen2.5:7b", payload={"prompt": "2"})
    q._start_worker()
    q.resume()
    assert q.wait(a1, 10) and q.wait(a2, 10)
    time.sleep(0.3)
    assert apagados == [("qwen2.5:7b", True)]          # só depois da última: a1 tinha a próxima do mesmo modelo
    assert a2.meta["lifecycle_action"].endswith("apagado do disco")

    monkeypatch.setattr(disco, "livre_gb", lambda: 160.0)   # com 150 GB livres o modelo fica
    a3 = q.submit(app, kind="generate", model="qwen2.5:7b", payload={"prompt": "3"})
    assert q.wait(a3, 10)
    time.sleep(0.3)
    assert len(apagados) == 1


def test_status_mostra_todos_os_downloads_em_andamento(monkeypatch):
    """03/12/2026: o painel só mostrava um paraquedas; com dois pulls juntos, os dois têm que aparecer."""
    import threading
    from gateway import disco
    monkeypatch.setattr(disco, "garantir_download", lambda *a, **k: {"ok": True, "livre_gb": 100.0})
    monkeypatch.setattr(ai_queue, "_versao_cache", {})
    monkeypatch.setattr(ai_queue.shutil, "disk_usage", lambda p: type("U", (), {"free": 100 * 1024 ** 3})())
    from gateway import hestia
    monkeypatch.setattr(hestia, "espaco_modelos_ollama", lambda: {"externo": False})
    entrou, solta = threading.Barrier(3), threading.Event()

    class Pull(FakeOllama):
        def __call__(self, req):
            if req.url.path == "/api/version":
                return httpx.Response(200, json={"version": "0.21.2"})
            if req.url.path == "/api/pull":
                entrou.wait(5)
                solta.wait(5)
                linhas = [{"status": "pulling", "total": 100, "completed": 50}, {"status": "success"}]
                return httpx.Response(200, content="".join(json.dumps(x) + "\n" for x in linhas).encode())
            return super().__call__(req)

    q = make_queue(Pull(), start=False)
    ts = [threading.Thread(target=q.pull, args=(m,)) for m in ("gemma2:9b", "qwen2.5:7b")]
    for t in ts:
        t.start()
    entrou.wait(5)
    assert {p["model"] for p in q.status()["baixando_todos"]} == {"gemma2:9b", "qwen2.5:7b"}
    solta.set()
    for t in ts:
        t.join(5)
    assert q.status()["baixando_todos"] == []


def test_tarefa_de_fundo_cede_a_vez_ao_pedido_urgente(monkeypatch):
    """Falador, 03/12/2026: o Diretor (P1) esperou 11 min atrás de um julgar do Investigador (P4)."""
    ordem = []
    lento = threading.Event()

    def fake(req: httpx.Request):
        path = req.url.path
        body = json.loads(req.content or b"{}")
        if path == "/api/generate" and "prompt" in body:
            ordem.append(body["prompt"])
            if body["prompt"] == "fundo" and not lento.is_set():
                lento.set()

                def linhas():
                    for _ in range(200):
                        time.sleep(0.02)
                        yield b'{"response":"x","done":false}\n'
                    yield b'{"response":"","done":true,"eval_count":1,"prompt_eval_count":1}\n'
                return httpx.Response(200, content=linhas())
        return FakeOllama()(req)

    monkeypatch.setattr(ai_queue.AIQueue, "CEDER_APOS_S", 0.0)
    q = make_queue(fake)
    registry.register(manifest("inv", ai={"providers": ["ollama"], "models": ["*"], "priority": 4}))
    registry.register(manifest("fal", ai={"providers": ["ollama"], "models": ["*"], "priority": 1}))
    t_fundo = q.submit(registry.get("inv"), kind="generate", model="qwen2.5:7b", payload={"prompt": "fundo"})
    assert lento.wait(5)
    t_urg = q.submit(registry.get("fal"), kind="generate", model="qwen2.5:7b", payload={"prompt": "urgente"})
    assert q.wait(t_urg, 10)["response"].startswith("eco:")
    assert q.wait(t_fundo, 10)["response"].startswith("eco:")     # voltou para a fila e terminou depois
    assert ordem == ["fundo", "urgente", "fundo"]
    assert t_fundo.meta["cedeu"] == 1 and t_fundo.status == "completed"


def test_tarefa_urgente_ou_que_ja_cedeu_demais_nao_cede():
    q = make_queue(FakeOllama(), start=False)
    registry.register(manifest("inv", ai={"providers": ["ollama"], "models": ["*"], "priority": 4}))
    registry.register(manifest("fal", ai={"providers": ["ollama"], "models": ["*"], "priority": 1}))
    fundo = q.submit(registry.get("inv"), kind="generate", model="qwen2.5:7b", payload={"prompt": "a"})
    q._heap.remove(fundo)
    fundo.started_at = time.time() - 600
    assert q._deve_ceder(fundo) is False                             # ninguém urgente esperando
    q.submit(registry.get("fal"), kind="generate", model="qwen2.5:7b", payload={"prompt": "b"})
    assert q._deve_ceder(fundo) is True
    fundo.meta["cedeu"] = q.CEDER_MAX
    assert q._deve_ceder(fundo) is False                             # não fica sem andar
    fundo.meta["cedeu"] = 0
    fundo.priority = 3
    assert q._deve_ceder(fundo) is False                             # só P4/P5 cedem


def test_download_que_cai_por_rede_tenta_de_novo(monkeypatch):
    """04/12/2026: o registro do Ollama dava "connection reset by peer" e o vídeo perdia o modelo."""
    q = make_queue(FakeOllama(), start=False)
    monkeypatch.setattr(q, "PULL_ESPERA_S", 0)
    respostas = [(False, "read tcp: connection reset by peer"), (False, "max retries exceeded"), (True, "")]
    chamadas = []
    monkeypatch.setattr(q, "pull", lambda m: chamadas.append(m) or respostas.pop(0))
    t = ai_queue.Task(priority=1, seq=0, task_id="x", app="demo", model="gemma2:9b", category="videos", title="", kind="generate")
    assert q._ensure_model(t) == "gemma2:9b" and len(chamadas) == 3
    chamadas.clear()
    monkeypatch.setattr(q, "pull", lambda m: chamadas.append(m) or (False, "pull model manifest: file does not exist"))
    with pytest.raises(RuntimeError):
        q._ensure_model(t)
    assert len(chamadas) == 1                                       # erro de verdade não insiste


def test_ollama_caido_sozinho_tenta_religar_e_aborta_pull_falso(monkeypatch):
    """26/12/2026: se o Ollama cair sozinho (fora do modo calor), tenta religar em vez de tentar 4 pulls falsos."""
    from gateway import macmem, talos_calor
    q = make_queue(FakeOllama(), start=False)
    estado = {"up": False, "religou": 0, "pulls": 0}
    monkeypatch.setattr(macmem, "ativo", lambda: True)
    monkeypatch.setattr(talos_calor, "ativo", lambda: False)
    monkeypatch.setattr(q, "ollama_up", lambda: estado["up"])
    monkeypatch.setattr(q, "installed_models", lambda: [{"name": "nomic-embed-text:latest", "size_gb": 0.3}] if estado["up"] else [])
    monkeypatch.setattr(q, "pull", lambda m: (estado.__setitem__("pulls", estado["pulls"] + 1) or (False, "Connection refused")))

    def _fake_start():
        estado["religou"] += 1
        estado["up"] = True

    monkeypatch.setattr(q, "_start_ollama", _fake_start)
    t = ai_queue.Task(priority=1, seq=0, task_id="e1", app="falador", model="nomic-embed-text:latest",
                      category="governanca", title="", kind="embed")
    assert q._ensure_model(t) == "nomic-embed-text:latest"
    assert estado["religou"] == 1 and estado["pulls"] == 0

    # Em modo calor ativo: NÃO religa Ollama e aborta sem tentar pull falso
    estado["up"] = False
    q._ollama_auto_ts = 0.0
    monkeypatch.setattr(talos_calor, "ativo", lambda: True)
    with pytest.raises(RuntimeError, match="Ollama fora do ar"):
        q._ensure_model(t)
    assert estado["religou"] == 1 and estado["pulls"] == 0


def test_nao_ha_mais_modelo_base_fixo_no_ssd():
    """22/12/2026 (Felipe): quem fica é escolha do Prometeu com o Zeus (disco.motivo_para_ficar), não uma lista."""
    q = make_queue(FakeOllama())
    assert q.is_protected("qwen2.5-coder:7b")[0] is False
    assert q.is_protected("qwen2.5-coder:14b")[0] is False
    assert q.is_protected("qwen2.5-coder:32b")[0] is False      # os outros tamanhos seguem a regra normal


def test_evict_all_protege_ativo_e_cooldown_ssd_evita_loop(monkeypatch):
    from gateway import config, disco, hestia
    # Em testes, o default da fila nunca aponta para :11434 real
    q_default = ai_queue.AIQueue(start_worker=False)
    assert q_default.ollama_url == "http://ollama.bloqueado.test:11434"
    assert config.OLLAMA_URL == "http://ollama.bloqueado.test:11434"

    ejetados = []

    def fake(req):
        if req.url.path == "/api/ps":
            return httpx.Response(200, json={"models": [
                {"name": "qwen2.5-coder:7b", "size_vram": 4 * 1024**3},
                {"name": "phi4:14b", "size_vram": 8 * 1024**3},
            ]})
        if req.url.path == "/api/generate" and json.loads(req.content).get("keep_alive") == 0:
            ejetados.append(json.loads(req.content)["model"])
            return httpx.Response(200, json={})
        if req.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.21.2"})
        return httpx.Response(200, json={"models": []})

    q = make_queue(fake, start=False)
    q._active = ai_queue.Task(priority=4, seq=1, task_id="t_run", app="admin", category="sdlc",
                              title="", model="qwen2.5-coder:7b", kind="generate")
    n = q.evict_all()
    assert n == 1
    assert ejetados == ["phi4:14b"]  # nunca ejeta o modelo ativo

    # _after em tarefa que falhou sem carregar não dispara POST /api/generate
    ejetados.clear()
    t_fail = ai_queue.Task(priority=4, seq=2, task_id="t_fail", app="investigador", category="investigador",
                           title="", model="qwen2.5vl:3b", kind="generate", status="failed")
    q._after(t_fail, "qwen2.5vl:3b")
    assert ejetados == []

    # pull falho por SSD entra em cooldown curto sem refazer faxina repetida
    faxinas = []
    monkeypatch.setattr(hestia, "espaco_modelos_ollama", lambda: {"externo": False})
    monkeypatch.setattr(disco, "garantir_download", lambda *a, **k: faxinas.append(1) or {"ok": False, "livre_gb": 19.0, "feito": []})
    monkeypatch.setattr(ai_queue.shutil, "disk_usage", lambda p: type("U", (), {"free": int(19.0 * 1024**3)})())
    ok1, _ = q.pull("qwen2.5vl:3b")
    ok2, why2 = q.pull("qwen2.5vl:3b")
    assert ok1 is False and ok2 is False and "cooldown" in why2
    assert len(faxinas) == 1


def test_visao_com_imagens_sobe_num_ctx_para_8192(monkeypatch):
    """Imagens consomem tokens visuais: submit() precisa subir num_ctx de 4096 para 8192."""
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (True, {"livre_gb": 12.0, "nome": "normal", "nivel": 1, "swap_gb": 0.0}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": 12.0, "nome": "normal", "nivel": 1, "swap_gb": 0.0})
    fake = FakeOllama()
    q = make_queue(fake)
    monkeypatch.setattr(q, "installed_models", lambda: [{"name": "qwen2.5vl:7b", "size_gb": 6.0}])
    monkeypatch.setattr(q, "model_context_max", lambda m: 32768)
    registry.register(manifest(ai={"providers": ["ollama"], "models": ["qwen2.5vl:7b"], "priority": 3}))
    t = q.submit(
        registry.get("demo"),
        kind="generate",
        model="qwen2.5vl:7b",
        payload={"prompt": "Descreva os 2 quadros.", "images": ["img1_b64", "img2_b64"],
                 "options": {"num_ctx": 4096, "num_predict": 700}},
    )
    q.wait(t, 10)
    gen = [b for p, b in fake.calls if p == "/api/generate" and "prompt" in b][0]
    assert gen["options"]["num_ctx"] == 8192


def test_after_nao_gera_model_delete_denied_para_core_nem_fila(monkeypatch):
    """_after() não deve disparar delete_model() em modelo core ou já em uso na fila (evita falso denied)."""
    from gateway import audit, disco
    monkeypatch.setattr(disco, "guardar_modelos", lambda: False)
    q = make_queue(FakeOllama(), start=False)
    pais(apps=["demo"], modelos=["qwen2.5-coder:14b", "qwen2.5-coder:0.5b"])
    t_core = ai_queue.Task(priority=4, seq=1, task_id="t_core", app="demo", category="sdlc",
                           title="", model="qwen2.5-coder:14b", kind="generate", status="completed")
    q._after(t_core, "qwen2.5-coder:14b")

    t_q = ai_queue.Task(priority=4, seq=2, task_id="t_q", app="demo", category="socrates",
                        title="", model="qwen2.5-coder:0.5b", kind="generate", status="queued")
    q._heap.append(t_q)
    t_done = ai_queue.Task(priority=4, seq=3, task_id="t_done", app="demo", category="socrates",
                           title="", model="qwen2.5-coder:0.5b", kind="generate", status="completed")
    q._after(t_done, "qwen2.5-coder:0.5b")

    negados = [e for e in audit.list_events(module="ai", status="denied") if e["action"] == "model_delete_denied"]
    assert negados == []


def test_guardiao_nao_burla_trava_swap_para_modelo_grande(monkeypatch):
    """Com swap >= 4.5 GB, modelos > 5 GB não podem furar o macmem.cabe() pelo fallback 0.6x."""
    from gateway import macmem
    monkeypatch.setenv("GATEWAY_MEM_GUARD", "1")
    monkeypatch.setattr(macmem, "cabe", lambda precisa, ja=0.0: (False, {"livre_gb": 7.5, "nome": "aviso", "nivel": 2, "swap_gb": 6.5, "total_gb": 16.0}))
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=3.0: {"livre_gb": 7.5, "nome": "aviso", "nivel": 2, "swap_gb": 6.5, "total_gb": 16.0})
    q = make_queue(FakeOllama(), start=False)
    q.GUARDA_ESPERA_S = 0
    monkeypatch.setattr(q, "installed_models", lambda: [{"name": "qwen2.5-coder:14b", "size_gb": 9.0}])
    t = ai_queue.Task(priority=4, seq=1, task_id="t_swap", app="admin", category="sdlc",
                      title="", model="qwen2.5-coder:14b", kind="generate", blocked_reason="waiting_memory",
                      payload={"prompt": "oi", "options": {"num_ctx": 4096}})
    with pytest.raises(RuntimeError, match="memória do Mac insuficiente"):
        q._guardar_memoria(t, "qwen2.5-coder:14b")


def test_is_protected_distingue_tags_e_auto_lifecycle_nao_gera_denied(monkeypatch):
    """Tags distintas (0.5b vs 14b) não colidem na fila e auto_lifecycle respeita modelo core sem denied."""
    from gateway import arena_prometeu, audit
    monkeypatch.setattr(arena_prometeu, "tem_todas_as_provas", lambda m: True)   # base testado
    q = make_queue(FakeOllama(), start=False)
    pais(apps=["falador"], modelos=["qwen2.5-coder:14b", "qwen2.5-coder:0.5b", "phi4:14b"])
    q._heap.append(ai_queue.Task(priority=4, seq=1, task_id="t14", app="falador", category="sdlc",
                                 title="", model="qwen2.5-coder:14b", kind="generate", status="queued"))
    assert q.is_protected("qwen2.5-coder:0.5b")[0] is False
    assert q.is_protected("qwen2.5-coder:14b")[0] is True

    t_auto = ai_queue.Task(priority=1, seq=2, task_id="t_auto_phi", app="falador", category="videos",
                           title="", model="phi4:14b", kind="generate", auto_lifecycle=True, status="completed")
    q._after(t_auto, "phi4:14b")
    assert "protegido" in (t_auto.meta.get("lifecycle_action") or "")
    neg = [e for e in audit.list_events(module="ai", status="denied") if e["action"] == "model_delete_denied"]
    assert neg == []


def test_descarta_ficha_tecnica_orfa_e_mantem_pausa_se_ollama_nao_subir(monkeypatch):
    """Tarefas internas ficha_tecnica/prova_codigo órfãs são limpas no reinício e resume() não solta fila sem Ollama."""
    from gateway import db
    pais(apps=["gateway", "falador"], modelos=["phi3:3.8b", "gemma:2b", "qwen2.5:7b"])
    now = time.time()
    for tid, app, cat, mod in (
        ("t_ficha", "gateway", "ficha_tecnica", "phi3:3.8b"),
        ("t_prova", "gateway", "prova_codigo", "gemma:2b"),
        ("t_ext", "falador", "videos", "qwen2.5:7b"),
    ):
        db.execute(
            "INSERT INTO ai_tasks(task_id, app, category, title, model, kind, priority, status, created_at) "
            "VALUES(?, ?, ?, 'x', ?, 'chat', 5, 'queued', ?)",
            (tid, app, cat, mod, now),
        )
        db.execute("INSERT INTO ai_task_io(task_id, payload, meta, auto_lifecycle) VALUES(?, '{}', '{}', 0)", (tid,))

    q = ai_queue.AIQueue(start_worker=False)
    try:
        assert [t.task_id for t in q._heap] == ["t_ext"]
        assert db.one("SELECT status FROM ai_tasks WHERE task_id='t_ficha'")["status"] == "cancelled"
        assert db.one("SELECT status FROM ai_tasks WHERE task_id='t_prova'")["status"] == "cancelled"

        # Se Ollama estava fechado e não sobe no resume(), a fila continua pausada em vez de falhar tudo
        q._paused = True
        q._ollama_closed = True
        monkeypatch.setattr(q, "ollama_up", lambda: False)
        monkeypatch.setattr(ai_queue.subprocess, "run", lambda *a, **k: None)
        monkeypatch.setattr(ai_queue.time, "sleep", lambda *a, **k: None)
        q.resume()
        assert q._paused is True
        assert q._ollama_closed is True
    finally:
        q._http.close()
