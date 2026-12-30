"""Modelo pago por API: chave validada antes de guardar, lista filtrada, fila só para a esteira, degrau na esteira."""
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from gateway import config, db, modelos_api
from gateway.main import app

ADM = {"Authorization": "Bearer admin-test"}
CHAVE = "xai-chave-de-teste-123456"


class Http:
    def __init__(self, status=200):
        self.status, self.pedidos = status, []

    def get(self, url, headers=None, timeout=None):
        self.pedidos.append(url)
        return SimpleNamespace(status_code=self.status, text=f"chave {CHAVE} recusada",
                               json=lambda: {"data": [{"id": "grok-9"}, {"id": "grok-image-1"}, {"id": "models/g-2"}]})


@pytest.fixture(autouse=True)
def env_de_mentira(tmp_path, monkeypatch):
    monkeypatch.setattr(modelos_api, "ENV", tmp_path / ".env")
    monkeypatch.delenv("ESTEIRA_API_XAI", raising=False)
    (tmp_path / ".env").write_text("OUTRA=1\n")
    db.kv_set(modelos_api.KV, {})
    monkeypatch.setattr(modelos_api, "atualizar_precos", lambda: None)   # teste não busca preço na internet
    yield
    os.environ.pop("ESTEIRA_API_XAI", None)


def test_lista_filtra_e_recusa_nao_vaza_a_chave():
    assert modelos_api.listar_modelos("xai", CHAVE, http=Http()) == ["g-2", "grok-9"]
    with pytest.raises(modelos_api.ApiErro) as e:
        modelos_api.listar_modelos("xai", CHAVE, http=Http(401))
    assert "401" in str(e.value) and CHAVE not in str(e.value)


def test_openrouter_confere_a_chave_antes_da_lista_publica():
    h = Http()
    modelos_api.listar_modelos("openrouter", CHAVE, http=h)
    assert h.pedidos[0].endswith("/key")


def test_so_guarda_chave_aceita_e_nunca_a_devolve(monkeypatch):
    c = TestClient(app)
    monkeypatch.setattr(modelos_api.httpx, "get", Http(401).get)
    r = c.post("/v1/admin/modelos-api/validar", json={"empresa": "xai", "chave": CHAVE}, headers=ADM).json()
    assert r["ok"] is False and not modelos_api.chave("xai")
    monkeypatch.setattr(modelos_api.httpx, "get", Http().get)
    r = c.post("/v1/admin/modelos-api/validar", json={"empresa": "xai", "chave": CHAVE}, headers=ADM).json()
    assert r["modelos"] == ["g-2", "grok-9"] and modelos_api.chave("xai") == CHAVE
    assert modelos_api.ENV.read_text() == f"OUTRA=1\nESTEIRA_API_XAI={CHAVE}\n"
    assert CHAVE not in c.get("/v1/admin/modelos-api", headers=ADM).text


def test_chave_com_quebra_de_linha_nao_entra_no_env():
    r = TestClient(app).post("/v1/admin/modelos-api/validar", headers=ADM,
                             json={"empresa": "xai", "chave": "abcdefgh\nADMIN_TOKEN=x"}).json()
    assert r["ok"] is False and modelos_api.ENV.read_text() == "OUTRA=1\n"


def test_sem_token_admin_nao_entra():
    assert TestClient(app).get("/v1/admin/modelos-api").status_code == 401


def test_fila_da_esteira_na_ordem_so_com_chave_e_dentro_do_teto(monkeypatch):
    assert modelos_api.modelos_da_esteira() == ([], "desligado")
    db.kv_set(modelos_api.KV, {"empresa": "xai", "modelo": "grok-9", "uso": "reserva"})     # formato antigo
    assert modelos_api.modelos_da_esteira() == ([], "desligado")
    monkeypatch.setenv("ESTEIRA_API_XAI", CHAVE)
    assert modelos_api.modelos_da_esteira() == (["api/xai/grok-9"], "reserva")
    monkeypatch.setattr(modelos_api, "MAX_DIA", 0)
    assert modelos_api.modelos_da_esteira() == ([], "desligado")


def test_salva_a_ordem_recebida_sem_repetir_e_so_com_chave(monkeypatch):
    monkeypatch.setenv("ESTEIRA_API_XAI", CHAVE)
    monkeypatch.delenv("ESTEIRA_API_OPENAI", raising=False)
    c = TestClient(app)
    b, a = {"empresa": "xai", "modelo": "b"}, {"empresa": "xai", "modelo": "a"}
    r = c.post("/v1/admin/modelos-api/escolher", json={"fila": [b, a, b], "uso": "primeiro"}, headers=ADM)
    assert r.json()["fila"] == [b, a]
    assert modelos_api.modelos_da_esteira() == (["api/xai/b", "api/xai/a"], "primeiro")
    sem = {"empresa": "openai", "modelo": "x"}
    assert c.post("/v1/admin/modelos-api/escolher", json={"fila": [sem]}, headers=ADM).status_code == 409
    assert c.post("/v1/admin/modelos-api/testar", json=sem, headers=ADM).json()["ok"] is False


def test_chama_pelo_langchain_e_devolve_no_formato_do_ollama(monkeypatch):
    visto = {}

    class Falso:
        def invoke(self, msgs):
            visto["msgs"] = msgs
            return SimpleNamespace(text=" oi ", usage_metadata={"input_tokens": 3, "output_tokens": 1})

    monkeypatch.setenv("ESTEIRA_API_XAI", CHAVE)
    monkeypatch.setattr(modelos_api, "_cliente", lambda e, m, t: visto.update(e=e, m=m) or Falso())
    r = modelos_api.executar("generate", "api/xai/pasta/grok-9", {"system": "s", "prompt": "p"})
    assert (r["response"], r["eval_count"], visto["m"]) == ("oi", 1, "pasta/grok-9")
    assert visto["msgs"] == [("system", "s"), ("user", "p")]


def test_cliente_langchain_monta_para_os_dois_tipos(monkeypatch):
    monkeypatch.setenv("ESTEIRA_API_XAI", CHAVE)
    monkeypatch.setenv("ESTEIRA_API_ANTHROPIC", CHAVE)
    assert type(modelos_api._cliente("xai", "grok-9", 5)).__name__ == "ChatOpenAI"
    assert type(modelos_api._cliente("anthropic", "claude-x", 5)).__name__ == "ChatAnthropic"


def test_pela_fila_so_a_esteira(monkeypatch):
    from gateway import ai_queue
    from gateway.main import _q
    monkeypatch.setattr(modelos_api, "executar", lambda *a, **k: {"response": "OK", "done": True})
    adm = {"name": "admin", "status": "active", "admin": True, "manifest": {}}
    with pytest.raises(ai_queue.QueueDenied):
        _q().submit(adm, kind="generate", model="api/xai/grok-9", payload={"prompt": "p"}, caller="hermes")
    t = _q().submit(adm, kind="generate", model="api/xai/grok-9", payload={"prompt": "p"}, category="sdlc",
                    caller="sdlc")
    assert _q().wait(t, 10)["response"] == "OK"


def test_so_quatro_chamadas_pagas_por_dia(monkeypatch):
    from gateway import ai_queue
    from gateway.main import _q
    assert modelos_api.MAX_DIA == 4
    monkeypatch.setattr(modelos_api, "executar", lambda *a, **k: {"response": "OK", "done": True})
    adm = {"name": "admin", "status": "active", "admin": True, "manifest": {}}
    pedir = lambda: _q().submit(adm, kind="generate", model="api/xai/grok-9", payload={"prompt": "p"},
                                category="sdlc", caller="sdlc")
    for _ in range(4 - modelos_api.usadas_hoje()):
        _q().wait(pedir(), 10)
    with pytest.raises(ai_queue.QueueDenied):
        pedir()
    assert modelos_api.usadas_hoje() == 4


def test_aviso_vai_ao_grupo_de_novidades_com_fila(monkeypatch):
    from gateway import whatsapp
    visto = []
    monkeypatch.setattr(whatsapp, "enviar", lambda a, kind, body: visto.append(body) or (200, {"ok": True}))
    modelos_api.avisar_grupo("oi", "r1").join(5)
    assert visto == [{"to": modelos_api.GRUPO_AVISO, "text": "oi", "fila": True, "client_ref": "r1"}]


def test_preco_das_duas_tabelas_e_custo_por_modelo():
    precos = modelos_api.extrair_precos(
        {"gemini/g-2": {"litellm_provider": "gemini", "mode": "chat", "input_cost_per_token": 1e-6, "output_cost_per_token": 2e-6},
         "voz": {"litellm_provider": "openai", "mode": "audio", "input_cost_per_token": 1}},
        {"data": [{"id": "d/v4", "pricing": {"prompt": "0.000003", "completion": "0.000004"}},
                  {"id": "auto", "pricing": {"prompt": "-1", "completion": "-1"}}]})
    assert precos == {"google/g-2": [1e-6, 2e-6], "openrouter/d/v4": [3e-6, 4e-6]}
    db.kv_set(modelos_api.KV_PRECOS, {"quando": 9e9, "precos": precos})
    db.garantir_modelo("api/openrouter/d/v4")
    db.execute("DELETE FROM ai_tasks WHERE model LIKE 'api/%'")
    db.kv_set("sdlc_partes", [{"nivel": "api", "modelo": "api/openrouter/d/v4", "ok": True, "quando": 9e9},
                              {"nivel": "api", "modelo": "api/openrouter/d/v4", "ok": False, "quando": 9e9},
                              {"nivel": "senior", "modelo": "phi4:14b", "ok": True, "quando": 9e9}])
    from gateway.main import _q
    modelos_api.db.execute("INSERT INTO ai_tasks(task_id,app,category,title,model,kind,priority,status,created_at,"
                           "prompt_chars,eval_count,prompt_eval_count) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                           ("t-preco", "admin", "sdlc", "", "api/openrouter/d/v4", "generate", 0, "completed", 9e9, 1, 100, 1000))
    [x] = modelos_api.desempenho()
    assert (x["acertos"], x["erros"], x["chamadas"], x["custo_usd"]) == (1, 1, 1, round(1000 * 3e-6 + 100 * 4e-6, 4))
    db.execute("DELETE FROM ai_tasks WHERE task_id='t-preco'")
    db.kv_set("sdlc_partes", [])
