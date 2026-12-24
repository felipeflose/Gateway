"""Tártaro, família procs: app_down de leitura única e job_started "Bootstrap failed: 5" de job já carregado."""
from gateway import main, procs


def _vigiar(monkeypatch, leituras):
    quedas = []
    monkeypatch.setattr(main, "_app_parou", quedas.append)
    monkeypatch.setattr(main.audit, "record", lambda *a, **k: None)
    monkeypatch.setattr(main.db, "kv_set", lambda *a, **k: None)
    ultimo, suspeitas = {}, set()
    for r in leituras:
        main._vigiar_app("x", r, ultimo, suspeitas)
    return quedas


def test_uma_leitura_parada_nao_e_queda(monkeypatch):
    assert _vigiar(monkeypatch, [True, False, True, False, True]) == []


def test_parada_confirmada_e_queda_uma_vez_so(monkeypatch):
    assert _vigiar(monkeypatch, [True, False, False, False]) == ["x"]


def _job_start(monkeypatch, tmp_path, respostas):
    (tmp_path / "com.x.plist").write_text("")
    monkeypatch.setattr(procs, "AGENTS_DIR", tmp_path)
    monkeypatch.setattr(procs, "_mark_intent", lambda **k: None)
    monkeypatch.setattr(procs.audit, "record", lambda *a, **k: None)
    monkeypatch.setattr(procs, "_run", lambda cmd, timeout=10: respostas[cmd[1]])
    return procs.job_start("com.x")["ok"]


_FALHOU = (5, "Bootstrap failed: 5: Input/output error")


def test_job_ja_carregado_nao_e_erro(monkeypatch, tmp_path):
    assert _job_start(monkeypatch, tmp_path, {"bootstrap": _FALHOU, "print": (0, ""), "kickstart": (0, "")})


def test_job_que_nao_carrega_continua_erro(monkeypatch, tmp_path):
    assert not _job_start(monkeypatch, tmp_path, {"bootstrap": _FALHOU, "print": (113, "Could not find service")})
