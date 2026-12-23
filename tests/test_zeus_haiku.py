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
    monkeypatch.setattr(zeus_haiku, "MODELO", "claude/haiku")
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


def test_negado_so_pergunta_de_novo_em_3_horas_mas_o_felipe_pode(haiku):
    haiku.texto = '```json\n{"aprova": false, "porque": "pode esperar"}\n```'
    zeus_haiku.pedir("argos", MOTIVO, agora=1000.0)
    assert zeus_haiku.pedir("argos", MOTIVO, agora=2000.0)["guardada"] is True and len(haiku.pedidos) == 1
    zeus_haiku.pedir("argos", MOTIVO, agora=2000.0, de_novo=True)
    zeus_haiku.pedir("argos", MOTIVO, agora=2000.0 + 3 * 3600)
    assert len(haiku.pedidos) == 3


@pytest.mark.parametrize("texto", ["não sei", '{"aprova": "talvez"}', "[1]"])
def test_sem_resposta_boa_do_haiku_ninguem_e_aprovado(haiku, texto):
    haiku.texto = texto
    r = zeus_haiku.pedir("hestia", MOTIVO, agora=1000.0)
    assert r["aprova"] is False and r["quem"] == "sem_haiku" and r["ate"] == 1600.0


def test_haiku_fora_do_ar_ninguem_e_aprovado(haiku, monkeypatch):
    haiku.erro = RuntimeError("limite da assinatura")
    assert zeus_haiku.pedir("hestia", MOTIVO, agora=1000.0)["quem"] == "sem_haiku"
    monkeypatch.setattr(zeus_haiku.claude_fila, "pode_usar", lambda: (False, "teto do dia"))
    assert zeus_haiku.pedir("argos", MOTIVO, agora=1000.0)["quem"] == "sem_haiku" and len(haiku.pedidos) == 1


@pytest.mark.parametrize("motivo", ["", None, "urgente!!"])
def test_pedido_incompleto_explica_como_pedir(haiku, motivo):
    with pytest.raises(ValueError, match="o que está parado"):
        zeus_haiku.pedir("hestia", motivo)
    assert haiku.pedidos == []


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
