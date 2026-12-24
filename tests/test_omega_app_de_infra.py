"""App de infraestrutura (só serviços, sem código) não é cobrada por venv, pasta de testes e Git."""
from gateway import db, maturidade_semideuses as ms


def _ctx(**kw):
    repo = {"existe": True, "py_files": 0, "git_ok": False, "tem_venv": False, "tem_tests_dir": False}
    return {"repo": repo, "reg": {"status": "active"}, "taxa_ai_24": 100.0, "taxa_aud_24": 0.0, "wa_dead": 0,
            "eg_del": 0, "del_crit": 0, "procs_cfg": [{"port": 5432}], "procs_total": 2, "procs_online": 2,
            "banco_info": {"banco": "x_db"}, "bkp_app": {"conferido": True}, **kw}


def _avaliar(monkeypatch, ctx):
    monkeypatch.setattr(ms, "fechar_resultado", lambda app, dims, itens, c, persistir=True: itens)
    return ms._avaliar_generico("infra", ctx, persistir=False)


def test_app_de_infra_e_medida_pelos_servicos_banco_e_backup(monkeypatch):
    itens = _avaliar(monkeypatch, _ctx())
    assert len(itens) == 100 and all(m["ok"] for m in itens)
    assert not any("venv" in m["nome"] or "Git" in m["nome"] for m in itens)
    fora = _avaliar(monkeypatch, _ctx(procs_online=1, bkp_app={}))
    assert sum(not m["ok"] for m in fora) == 20          # serviço fora e backup sem conferir continuam reprovando


def test_app_com_codigo_continua_cobrada_por_venv_testes_e_git(monkeypatch):
    repo = {"existe": True, "py_files": 3, "git_ok": False, "tem_venv": False, "tem_tests_dir": False}
    itens = _avaliar(monkeypatch, _ctx(repo=repo))
    assert sum(not m["ok"] for m in itens) == 30
