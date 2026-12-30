"""O Odisseu refina com o agy pela fila; o modelo local é a reserva (Felipe, 22/12/2026)."""
import json
import time
import types

import pytest

from gateway import ai_queue, claude_fila, db, odisseu


@pytest.fixture
def claude(monkeypatch, tmp_path):
    """agy de mentira: guarda os comandos e devolve o que o teste mandar."""
    c = types.SimpleNamespace(cmds=[], saida={"status": "SUCCESS", "response": '{"conseguiu": true}',
                                              "usage": {"input_tokens": 5, "output_tokens": 7}})
    falso = tmp_path / "agy"
    falso.write_text("#!/bin/sh\n")
    monkeypatch.setattr(claude_fila, "AGY_BIN", falso)
    monkeypatch.setattr(claude_fila.hercules, "_sh", lambda cmd, **k: c.cmds.append(cmd) or types.SimpleNamespace(
        stdout=json.dumps(c.saida), stderr="", returncode=0))
    monkeypatch.setattr(claude_fila.macmem, "ativo", lambda: False)
    monkeypatch.setattr(odisseu, "MODELO_CLAUDE", "agy/rapido")
    return c


@pytest.fixture
def fila(monkeypatch):
    q = ai_queue.AIQueue()
    monkeypatch.setattr(ai_queue, "get_queue", lambda: q)
    return q


def test_refina_com_o_haiku_pela_pista_expressa(claude, fila):
    r = odisseu.pedir_llm("p", "refinar KAN-1")
    assert (r["ok"], r["model"], r["response"]) == (True, "agy/rapido", '{"conseguiu": true}')
    cmd = claude.cmds[0]
    assert cmd[1].startswith("--model=gemini-") and "--sandbox" in cmd and "--dangerously-skip-permissions" not in cmd
    t = db.one("SELECT * FROM ai_tasks WHERE task_id=?", (r["task_id"],))
    assert (t["status"], t["category"], t["model"]) == ("completed", "odisseu", "agy/rapido")


def test_haiku_falhou_o_modelo_local_assume_o_mesmo_card(claude, fila, monkeypatch):
    claude.saida = {"status": "ERROR", "error": "usage limit reached"}
    locais = []
    monkeypatch.setattr(odisseu, "_arma_odisseu", lambda modelo=None: locais.append(1) or ("phi4:14b", {}))
    monkeypatch.setattr(odisseu.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("sem rede")))
    r = odisseu.pedir_llm("p", "refinar KAN-1")
    assert locais and r["model"] == "phi4:14b"
    assert odisseu._claude_agora() == ""                     # descansa antes de tentar de novo
    assert claude_fila.pode_usar(time.time() + claude_fila.DESCANSO_S + 5)[0] is True


def test_teto_do_dia_e_memoria_critica_mandam_para_o_local(claude, fila, monkeypatch):
    odisseu.pedir_llm("p", "refinar KAN-1")
    monkeypatch.setattr(claude_fila, "MAX_DIA", 1)
    assert odisseu._claude_agora() == ""
    monkeypatch.setattr(claude_fila, "MAX_DIA", 9)
    assert odisseu._claude_agora() == "agy/rapido"
    monkeypatch.setattr(claude_fila.macmem, "ativo", lambda: True)
    monkeypatch.setattr(claude_fila.macmem, "estado", lambda: {"nivel": claude_fila.macmem.CRITICO})
    assert odisseu._claude_agora() == ""


def test_so_o_odisseu_usa_o_claude_na_fila(claude, fila):
    with pytest.raises(ai_queue.QueueDenied):
        fila.submit({"name": "admin", "admin": True, "manifest": {}}, kind="generate", model="agy/rapido",
                    payload={"prompt": "x"}, caller="atlas")
    assert claude.cmds == []


def test_rotulo_sdlc_nao_esconde_a_app_em_nenhuma_ordem():
    """22/12: `sdlc` virou app; o card do Gateway era conferido na pasta errada conforme a ordem dos rótulos."""
    for nome in ("sdlc", "gateway"):
        db.execute("INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 0, 0)",
                   (nome, json.dumps({"sdlc": {"pasta": "/x"}})))
    for labels in (["sdlc", "gateway"], ["gateway", "sdlc"], ["sdlc", "sdlc/gateway/pronto-para-ia"]):
        assert odisseu.descobrir_app(labels)[0] == "gateway"
    assert odisseu.descobrir_app(["sdlc", "pronto-para-ia"])[0] == "sdlc"


def test_a_pista_nunca_chama_o_claude_nem_o_pool_claude_do_agy(claude, fila):
    """Felipe, 30/12/2026: o agy é o N2 de todos. Até o pedido com o nome antigo vai ao agy."""
    claude.saida = {"status": "ERROR", "error": "usage limit reached"}
    with pytest.raises(claude_fila.ClaudeErro):
        claude_fila.executar("generate", "claude/haiku", {"prompt": "x"})
    assert [c[0] for c in claude.cmds] == [str(claude_fila.AGY_BIN)] * 2
    assert all("claude" not in c[1] and "--sandbox" in c for c in claude.cmds)
