import time
from collections import Counter

from fastapi.testclient import TestClient

from gateway import controle, db, main


def test_sao_400_metricas_sem_id_repetido_e_sem_inventar():
    ms = controle.metricas()
    assert len(ms) == 400 and len({m["id"] for m in ms}) == 400
    assert Counter(m["grupo"] for m in ms) == {"Fila de IA": 135, "Auditoria": 150, "Erros (Tártaro)": 45,
                                               "Entregas e agentes": 45, "Máquina": 25}
    assert next(m for m in ms if m["id"] == "maquina.livre_gb.atual")["valor"] is None   # banco vazio: sem dado


def test_valores_saem_do_banco():
    agora = time.time()
    for status, ts in (("ok", agora - 10), ("error", agora - 10), ("ok", agora - 2 * 86400)):
        db.execute("INSERT INTO audit_events (ts, module, action, status) VALUES (?, 'cerbero', 'x', ?)", (ts, status))
    v = {m["id"]: m["valor"] for m in controle.metricas(agora)}
    assert (v["audit.cerbero.eventos.24h"], v["audit.cerbero.erros.24h"], v["audit.cerbero.pct.24h"]) == (2, 1, 50.0)
    assert v["audit.cerbero.eventos.7d"] == 3


def test_pagina_aberta_e_dados_so_com_token():
    controle._cache.update(em=0.0, dados=None)
    c = TestClient(main.app)
    assert "Sala de controle" in c.get("/controle").text
    assert c.get("/v1/admin/controle").status_code == 401
    r = c.get("/v1/admin/controle", headers={"Authorization": "Bearer admin-test"}).json()
    assert len(r["metricas"]) == 400 and set(r["agora"]) == {"tarefas", "eventos"}


def test_quadro_do_jano(tmp_path, monkeypatch):
    monkeypatch.setattr(controle.config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(controle.jano, "PROD", tmp_path / "nao-existe")
    monkeypatch.setattr(controle.jano, "QA", tmp_path / "nao-existe")
    (tmp_path / "jano" / "fila").mkdir(parents=True)
    (tmp_path / "jano" / "fila" / "a.json").write_text('{"ramo": "a", "quando": 1}')
    (tmp_path / "jano" / "historico.jsonl").write_text('{"ramo": "x", "status": "promovido"}\n{"ramo": "y", "status": "reprovado_qa"}\n')
    q = controle.quadro_do_jano()
    assert q["ligado"] is False and q["prod"] == "" and [p["ramo"] for p in q["fila"]] == ["a"]
    assert [e["ramo"] for e in q["entregas"]] == ["y", "x"]
