"""Conversas do Claude Code no banco (02/12/2026, Felipe: "até os prompts que a gente está conversando aqui, você
deveria registrar no banco... tem que ter o laço completo de tudo")."""
import json

from gateway import conversas, db


def _ev(uid, papel, conteudo, sessao="s1"):
    return json.dumps({"type": papel, "uuid": uid, "sessionId": sessao, "timestamp": "2026-12-02T21:00:00Z",
                       "message": {"role": papel, "content": conteudo}}, ensure_ascii=False) + "\n"


def test_grava_pedido_resposta_e_ferramenta_sem_duplicar(tmp_path, monkeypatch):
    monkeypatch.setenv("GATEWAY_CONVERSAS_DIR", str(tmp_path))
    arq = tmp_path / "-Users-felipeflose-Gateway" / "s1.jsonl"
    arq.parent.mkdir()
    arq.write_text(_ev("u1", "user", "faz as 3") +
                   _ev("a1", "assistant", [{"type": "text", "text": "feito"},
                                           {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]))
    assert conversas.sincronizar()["linhas"] == 2
    rows = {r["chave"]: r for r in db.query("SELECT * FROM claude_conversas")}
    assert rows["s1:u1"]["texto"] == "faz as 3" and rows["s1:u1"]["papel"] == "user"
    assert "feito" in rows["s1:a1"]["texto"] and "[ferramenta Bash]" in rows["s1:a1"]["texto"]
    assert rows["s1:u1"]["projeto"] == "-Users-felipeflose-Gateway"
    assert json.loads(rows["s1:u1"]["bruto"])["uuid"] == "u1"

    assert conversas.sincronizar()["linhas"] == 0                  # nada novo: não relê
    with arq.open("a") as f:
        f.write(_ev("u2", "user", [{"type": "tool_result", "content": "ok"}]))
        f.write('{"type": "user", "uuid": "meia')                  # linha ainda sendo escrita: espera
    assert conversas.sincronizar()["linhas"] == 1
    assert db.one("SELECT COUNT(*) n FROM claude_conversas")["n"] == 3

    db.kv_set(conversas.KV, {})                                   # perdeu o marcador: relê tudo sem duplicar
    conversas.sincronizar()
    assert db.one("SELECT COUNT(*) n FROM claude_conversas")["n"] == 3
