"""Quem escolhe a prioridade é sempre o Haiku, com as medidas na mão (Felipe, 22/12/2026)."""
import threading
import types
from concurrent.futures import Future

import pytest
from fastapi.testclient import TestClient

from gateway import ai_queue, db, panteao, zeus_haiku, zeus_metricas, zeus_pedido

MOTIVO = "3 limpezas paradas há 40 minutos; o SSD enche e a fila para"


@pytest.fixture
def haiku(monkeypatch):
    c = types.SimpleNamespace(pedidos=[], texto='{"aprova": true, "porque": "3 tarefas paradas"}', erro=None)

    class Fila:
        def submit(self, app, **k):
            c.pedidos.append(k)
            f = Future()
            f.set_exception(c.erro) if c.erro else f.set_result({"response": c.texto})
            return types.SimpleNamespace(future=f)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: Fila())
    monkeypatch.setattr(zeus_haiku, "LIGADOS", ("haiku",))
    monkeypatch.setattr(zeus_haiku.claude_fila, "pode_usar", lambda: (True, "ok"))
    monkeypatch.setattr(zeus_metricas, "medir", lambda a, agora=None: {"videos_esperando": 7})
    return c


def test_aprovado_vai_para_a_frente_e_o_haiku_viu_as_medidas(haiku):
    r = zeus_haiku.pedir("hestia", MOTIVO, agora=1000.0)
    assert (r["aprova"], r["quem"], r["medidas"]) == (True, "haiku", {"videos_esperando": 7})
    assert zeus_pedido.vigente("hestia", agora=2000.0)["motivo"] == MOTIVO
    k = haiku.pedidos[0]
    assert (k["model"], k["caller"]) == ("claude/haiku", "zeus")
    assert '"videos_esperando": 7' in k["payload"]["prompt"] and MOTIVO in k["payload"]["prompt"]


def test_prometeu_tambem_passa_pelo_haiku(haiku):
    haiku.texto = '{"aprova": false, "porque": "todas com provas"}'
    r = zeus_haiku.pedir("prometeu_arena", MOTIVO, agora=1000.0)
    assert r["agente"] == "prometeu" and r["aprova"] is False and len(haiku.pedidos) == 1
    assert zeus_pedido.vigente("prometeu", agora=1001.0) is None


def test_negado_nao_espera_mas_precisa_mudar_o_pedido(haiku):
    haiku.texto = '```json\n{"aprova": false, "porque": "pode esperar"}\n```'
    r = zeus_haiku.pedir("argos", MOTIVO, agora=1000.0)
    assert "mude o pedido" in r["como_corrigir"]
    assert zeus_haiku.pedir("argos", MOTIVO.upper() + " !!", agora=1001.0)["guardada"] is True and len(haiku.pedidos) == 1
    haiku.texto = '{"aprova": true, "porque": "agora sim"}'
    r = zeus_haiku.pedir("argos", MOTIVO + "; o Falador está fora do ar desde 20h", agora=1002.0)
    assert r["aprova"] is True and r["guardada"] is False and len(haiku.pedidos) == 2


def test_felipe_pergunta_de_novo_com_o_mesmo_texto(haiku):
    haiku.texto = '{"aprova": false, "porque": "pode esperar"}'
    zeus_haiku.pedir("argos", MOTIVO, agora=1000.0)
    assert zeus_haiku.pedir("argos", MOTIVO, agora=1001.0, de_novo=True)["guardada"] is False


def test_aviso_conta_ao_agente_por_que_foi_negado(haiku):
    assert zeus_haiku.aviso("argos") == zeus_haiku.AVISO
    haiku.texto = '{"aprova": false, "porque": "nada parado"}'
    zeus_haiku.pedir("argos", MOTIVO)
    assert "negado: nada parado" in zeus_haiku.aviso("argos") and "mude o pedido" in zeus_haiku.aviso("argos")
    assert zeus_haiku.aviso("hestia") == zeus_haiku.AVISO


def _escada(monkeypatch, **respostas):
    chamados = []

    def juiz(nome):
        def f(texto, agente):
            chamados.append(nome)
            r = respostas.get(nome, RuntimeError("fora do ar"))
            if isinstance(r, Exception):
                raise r
            return r
        return f
    monkeypatch.setattr(zeus_haiku, "JUIZES", {n: juiz(n) for n in zeus_haiku.JUIZES})
    monkeypatch.setattr(zeus_haiku, "LIGADOS", ("haiku", "agy", "nvidia", "prometeu"))
    return chamados


@pytest.mark.parametrize("quem,ordem", [
    ("haiku", ["haiku"]), ("agy", ["haiku", "agy"]), ("nvidia", ["haiku", "agy", "nvidia"]),
    ("prometeu", ["haiku", "agy", "nvidia", "prometeu"])])
def test_escada_na_ordem_do_felipe(monkeypatch, quem, ordem):
    chamados = _escada(monkeypatch, **{quem: {"aprova": True, "porque": "ok"}})
    assert zeus_haiku.julgar("hestia", MOTIVO, {})["quem"] == quem and chamados == ordem


def test_quem_nega_encerra_e_resposta_torta_passa_adiante(monkeypatch):
    chamados = _escada(monkeypatch, haiku={"aprova": False, "porque": "não"}, agy={"aprova": True, "porque": "sim"})
    assert zeus_haiku.julgar("hestia", MOTIVO, {})["aprova"] is False and chamados == ["haiku"]
    chamados = _escada(monkeypatch, haiku={"aprova": "talvez"}, agy={"aprova": True, "porque": "sim"})
    assert zeus_haiku.julgar("hestia", MOTIVO, {})["quem"] == "agy"


def test_todos_fora_nao_aprova_e_pode_pedir_na_hora(monkeypatch):
    chamados = _escada(monkeypatch)
    monkeypatch.setattr(zeus_metricas, "medir", lambda a, agora=None: {})
    assert zeus_haiku.pedir("hestia", MOTIVO, agora=1000.0)["quem"] == "ninguem"
    zeus_haiku.pedir("hestia", MOTIVO, agora=1001.0)
    assert len(chamados) == 8


def test_haiku_sem_vez_passa_adiante_sem_chamar(haiku, monkeypatch):
    monkeypatch.setattr(zeus_haiku.claude_fila, "pode_usar", lambda: (False, "teto do dia"))
    assert zeus_haiku.julgar("hestia", MOTIVO, {})["quem"] == "ninguem" and haiku.pedidos == []


def test_nvidia_e_prometeu_vao_pela_fila(haiku, monkeypatch):
    from gateway import forja_nvidia, nvidia, prometeu
    vistos = {}
    monkeypatch.setattr(nvidia, "pedir_json", lambda p, s, **k: vistos.update(k) or {"aprova": True, "porque": "ok"})
    assert zeus_haiku._nvidia("t", "hestia")["aprova"] is True
    assert vistos["quem"] == "zeus" and vistos["modelo"] in forja_nvidia.CANDIDATOS
    assert "zeus" in forja_nvidia.PELA_FILA
    monkeypatch.setattr(prometeu, "escolher_arma_para_tarefa", lambda f, **k: {"model": "bom:7b", "num_ctx": 4096})
    assert zeus_haiku._prometeu("t", "hestia")["aprova"] is True
    k = haiku.pedidos[-1]
    assert (k["model"], k["caller"], k["priority"], k["category"]) == ("bom:7b", "zeus", 0, "zeus")


@pytest.mark.parametrize("motivo", ["", None, "urgente!!"])
def test_pedido_incompleto_explica_como_pedir(haiku, motivo):
    with pytest.raises(ValueError, match="o que está parado"):
        zeus_haiku.pedir("hestia", motivo)
    assert haiku.pedidos == []


def test_nvidia_usa_a_que_mais_concluiu_em_24_horas():
    """22/12/2026: a primeira da lista (Kimi) travou 45 s; o Qwen respondeu em 3,5 s."""
    import time
    from gateway import forja_nvidia
    assert zeus_haiku._arma_nvidia() == forja_nvidia.armas("json", "zeus")[0]
    qwen = "nvidia/qwen/qwen4-35b-a3b"
    db.garantir_modelo(qwen)
    db.execute("INSERT INTO ai_tasks(task_id,app,category,title,model,kind,priority,status,created_at) "
               "VALUES('n1','gateway','hercules','x',?,'chat',0,'completed',?)", (qwen, time.time() - 60))
    assert zeus_haiku._arma_nvidia() == qwen


def test_ouvir_pega_o_campo_do_json_do_agente(haiku):
    zeus_haiku.ouvir("hestia", '{"status": "ok", "pedido_zeus": "%s"}' % MOTIVO)
    [t.join(5) for t in threading.enumerate() if t.name == "zeus-pedido-hestia"]
    assert zeus_pedido.vigente("hestia") is not None
    for texto in ('{"status": "ok"}', '{"pedido_zeus": ""}', '{"pedido_zeus": null}', '{"pedido_zeus": false}', "", None):
        zeus_haiku.ouvir("argos", texto)
    assert len(haiku.pedidos) == 1


def test_todo_agente_do_panteao_recebe_o_aviso(monkeypatch):
    vistos = []

    class Fila:
        _worker = types.SimpleNamespace(is_alive=lambda: True)

        def submit(self, app, **k):
            vistos.append(k["payload"]["prompt"])
            f = Future()
            f.set_result({"response": '{"ok": true}'})
            return types.SimpleNamespace(future=f, task_id="t", priority=3)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: Fila())
    assert panteao.pedir_llm("argos", "p", "teste")["ok"] is True
    assert "pedido_zeus" in vistos[0] and "quem depende disso" in vistos[0]


def test_medidas_da_fila_do_agente_e_dos_videos():
    agora = 100_000.0
    db.garantir_modelo("m:1b")
    db.execute("INSERT INTO apps(name, manifest, status, created_at, updated_at) VALUES('falador', '{}', 'active', 0, 0)")
    for i, (app, cat, st, criado, comecou) in enumerate([
            ("gateway", "hestia", "queued", agora - 300, None), ("gateway", "hestia", "completed", agora - 900, agora - 800),
            ("gateway", "hestia", "failed", agora - 900, agora - 860), ("falador", "videos", "queued", agora - 1500, None)]):
        db.execute("INSERT INTO ai_tasks(task_id,app,category,title,model,kind,priority,status,created_at,started_at) "
                   "VALUES(?,?,?,?,?,?,?,?,?,?)", (f"t{i}", app, cat, "x", "m:1b", "generate", 3, st, criado, comecou))
    m = zeus_metricas.medir("hestia", agora)
    assert (m["tarefas_do_agente_esperando"], m["espera_da_mais_antiga_s"], m["espera_media_24h_s"]) == (1, 300, 70)
    assert (m["concluidas_24h"], m["falhas_24h"], m["fila_toda_esperando"]) == (1, 1, 2)
    assert (m["videos_esperando"], m["video_mais_antigo_s"]) == (1, 1500)
    assert m["reclamacoes_do_socrates_24h"] == 0 and "llms_sem_as_6_provas" not in m


def test_medida_que_falha_nao_para_o_pedido(monkeypatch):
    monkeypatch.setattr(zeus_metricas.db, "query", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("banco")))
    assert zeus_metricas.medir("hestia")["fila"] is None


def test_provas_do_prometeu_entram_nas_medidas(monkeypatch):
    from gateway import arena_prometeu, atlas
    monkeypatch.setattr(atlas, "_modelos_instalados_fila", lambda: ["a:7b", "b:3b", "nomic-embed-text:latest"])
    monkeypatch.setattr(arena_prometeu, "tem_todas_as_provas", lambda m: m == "a:7b")
    m = zeus_metricas.medir("prometeu")
    assert (m["llms_instaladas"], m["llms_sem_as_6_provas"]) == (2, 1)


def test_rota_pede_explica_e_barra(haiku):
    from gateway.main import app
    c = TestClient(app)
    h = {"Authorization": "Bearer admin-test"}
    assert c.post("/v1/zeus/pedido", json={"agente": "hestia", "motivo": MOTIVO}).status_code == 401
    assert c.post("/v1/zeus/pedido", json={"agente": "hestia", "motivo": "logo"}, headers=h).status_code == 400
    assert c.post("/v1/zeus/pedido", json={"agente": "hestia", "motivo": MOTIVO}, headers=h).json()["aprova"] is True
    d = c.get("/v1/zeus/pedido", headers=h).json()
    assert "quem depende disso" in d["como_pedir"] and d["decisoes"]["hestia"]["medidas"] == {"videos_esperando": 7}


ADMIN = {"name": "admin", "admin": True, "manifest": {}}


@pytest.fixture
def fila_real(monkeypatch):
    q = ai_queue.AIQueue(start_worker=False)
    monkeypatch.setattr(q, "installed_models", lambda *a, **k: [])
    monkeypatch.setattr(ai_queue, "get_queue", lambda: q)
    monkeypatch.setattr(zeus_metricas, "medir", lambda a, agora=None: {})
    db.execute("INSERT INTO apps(name, manifest, status, created_at, updated_at) VALUES('falador', '{}', 'active', 0, 0)")

    def por(app, caller, idade_s, prio=3):
        t = q.submit({**ADMIN, "name": app}, kind="generate", model="m:1b", payload={"prompt": "x"}, category="general",
                     caller=caller, title="escrever roteiro", priority=prio)
        t.created_at -= idade_s
        return t
    return q, por


def test_aprovado_adianta_a_tarefa_que_ja_esperava(fila_real, monkeypatch):
    q, por = fila_real
    _escada(monkeypatch, haiku={"aprova": True, "porque": "ok"})
    outra, dela = por("falador", "agente_shorts", 0, 0), por("falador", "agente_roteirista", 900)
    zeus_haiku.pedir("agente_roteirista", MOTIVO)
    assert dela.priority == -1 and outra.priority == 0 and sorted(q._heap)[0] is dela
    assert db.one("SELECT priority FROM ai_tasks WHERE task_id=?", (dela.task_id,))["priority"] == -1


def test_vigia_pede_pela_app_parada_e_nao_repete(fila_real, monkeypatch):
    from gateway import zeus_porta
    monkeypatch.setattr(zeus_porta, "fila", lambda *a, **k: None)      # aqui o que se testa é a prioridade, não a porta
    import time
    q, por = fila_real
    chamados = _escada(monkeypatch, haiku={"aprova": False, "porque": "não"})
    por("falador", "agente_roteirista", 900)
    por("falador", "agente_shorts", 60)            # pouca espera
    por("admin", "atlas", 5000)                    # do Gateway: pede sozinho
    agora = time.time()
    assert zeus_haiku.vigiar(agora) == ["agente_roteirista"] and chamados == ["haiku"]
    assert "15 min" in db.kv_get(zeus_haiku.KV)["agente_roteirista"]["motivo"]
    assert zeus_haiku.vigiar(agora + 60) == []
    assert "agente_roteirista" in zeus_haiku.vigiar(agora + 1900)
    q.paused = True
    monkeypatch.setattr(q, "_held", lambda: True)
    assert zeus_haiku.vigiar(agora + 9000) == []


def test_atlas_e_odisseu_recebem_o_aviso(haiku, monkeypatch):
    from gateway import atlas, odisseu
    vistos = []

    class Fila:
        _worker = types.SimpleNamespace(is_alive=lambda: True)

        def submit(self, app, **k):
            vistos.append(k["payload"]["prompt"])
            f = Future()
            f.set_result({"response": '{"ok": true}'})
            return types.SimpleNamespace(future=f, task_id="t", priority=0)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: Fila())
    assert atlas.pedir_llm("p", "t")["ok"] and odisseu.pedir_llm("p", "t")["ok"]
    assert len(vistos) == 2 and all("pedido_zeus" in v for v in vistos)
