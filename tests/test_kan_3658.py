import time

from gateway import db, processo, tartaro

FONTE = {"tabela": "tartaro_erros", "tipo": "trabalho", "inicio": "criado_em", "fim": "resolvido_em", "status": "status",
         "alvo": "fingerprint", "ok": ["resolvido"], "ruim": ["ignorado"], "aberto": ["aberto"], "menos_e_bom": True}


def erro(agente, status, dias, agora, n=[0]):
    n[0] += 1
    db.execute("INSERT INTO tartaro_erros(erro_id, fingerprint, origem, agente, categoria_erro, severidade, motivo, erro_bruto, "
               "status, criado_em, atualizado_em, resolvido_em) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
               (f"e{n[0]}", f"f{n[0]}", "t", agente, "desconhecido", "media", "m", "m", status, agora - dias * 86400, agora,
                agora - dias * 86400 + 60 if status == "resolvido" else None))


def test_catalogo_28_agentes_10_processos():
    c = processo.catalogo()
    assert len(c["agentes"]) == 28
    for ps in c["agentes"].values():
        assert len(ps) == 10 and len({p["nome"] for p in ps}) == 10
        assert all(p["fonte"] in c["fontes"] for p in ps)


def test_linhas_filtra_janela_e_traz_aberto_antigo():
    agora = time.time()
    erro("x", "resolvido", 1, agora)
    erro("x", "resolvido", 40, agora)
    erro("x", "aberto", 40, agora)
    erro("y", "aberto", 1, agora)
    ls = processo.linhas(FONTE, {"agente": ["x"]}, agora)
    assert sorted(x["situacao"] for x in ls) == ["aberto", "ok"]
    ok = next(x for x in ls if x["situacao"] == "ok")
    assert round(ok["fim"] - ok["inicio"]) == 60 and ok["alvo"].startswith("f")


def test_status_pela_acao():
    agora = time.time()
    for acao in ("created", "failed", "outra"):
        db.execute("INSERT INTO audit_events(ts, module, action, status) VALUES(?,?,?,?)", (agora - 9, "jira", acao, "ok"))
    fonte = processo.catalogo()["fontes"]["jira"]
    ls = processo.linhas(fonte, {"module": ["jira"]}, agora)
    assert sorted(x["situacao"] for x in ls) == ["ok", "ruim"]


def test_medir_100_por_agente_sem_repetir_id():
    f = processo.medir(time.time())
    ids = [m["id"] for d in f["agentes"].values() for m in d["metricas"]]
    assert len(ids) == len(set(ids)) == 2800
    assert all(len(d["metricas"]) == 100 for d in f["agentes"].values())
    assert "cerbero.01.ritmo" in ids
    assert {"processo", "nome", "valor", "cor"} <= set(f["agentes"]["cerbero"]["metricas"][0])


def test_banco_vazio_nao_inventa_nota():
    d = processo.medir(time.time())["agentes"]["cerbero"]
    assert d["nota"] is None and d["cinza"] == 100 and d["verde"] == d["vermelho"] == 0


def test_nota_so_conta_o_medido():
    agora = time.time()
    for _ in range(7):
        erro("cerbero", "aberto", 5, agora)
    d = processo.medir(agora)["agentes"]["cerbero"]
    assert d["vermelho"] >= 3 and d["verde"] + d["vermelho"] + d["cinza"] == 100
    assert d["nota"] == round(100 * d["verde"] / (d["verde"] + d["vermelho"]), 1)


def test_rodar_grava_e_estado_le():
    assert processo.estado() == {"calculado_em": None, "agentes": {}}
    processo.rodar(123.0)
    assert processo.estado()["calculado_em"] == 123.0


def test_nao_mexe_na_maturidade():
    processo.rodar()
    assert db.query("SELECT agente FROM agente_maturidade") == []
    assert tartaro is not None


def test_uma_tabela_fora_do_ar_nao_derruba_o_resto(monkeypatch):
    agora = time.time()
    for _ in range(7):
        erro("cerbero", "aberto", 5, agora)
    real = db.query

    def query(sql, params=()):
        if "ai_tasks" in sql:
            raise RuntimeError("fora do ar")
        return real(sql, params)
    monkeypatch.setattr(db, "query", query)
    f = processo.medir(agora)
    assert any('"ia"' in x for x in f["falhas"])
    assert f["agentes"]["cerbero"]["vermelho"] >= 3 and len(f["agentes"]["zeus"]["metricas"]) == 100
