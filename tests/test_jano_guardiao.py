import json

from gateway import jano, jano_guardiao, maturidade_agentes, olimpo, panteao, playbooks


def test_e_guardiao_como_os_outros():
    assert panteao.PANTEAO["jano"]["n2_nome"] == "Hécate" and "jano" in panteao.ORDEM_PANTEAO
    assert "jano" in playbooks.AGENTES_PLAYBOOK and "jano" in maturidade_agentes.AVALIADORES_AGENTES
    assert "Jano" in playbooks.ler_playbook("jano")["conteudo"]


def test_saude_e_metas_saem_do_historico(tmp_path, monkeypatch):
    monkeypatch.setattr(jano_guardiao.config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(jano, "QA", tmp_path / "nao-existe")
    monkeypatch.setattr(jano, "PROD", tmp_path / "nao-existe")
    (tmp_path / "jano" / "fila").mkdir(parents=True)
    (tmp_path / "jano" / "historico.jsonl").write_text(
        "".join(json.dumps({"quando": 100.0, "status": s}) + "\n" for s in ("promovido", "prod_caida")))
    s = jano_guardiao.coletar_saude(200.0)
    assert (s["entregas_24h"], s["promovidas_7d"], s["prod_caida_7d"], s["ligado"]) == (2, 1, 1, False)
    ruins = {x["id"] for x in jano_guardiao.slos_agente(s)["violados"]}
    assert ruins == {"ja_ligado", "ja_qa", "ja_prod"}


def test_estado_e_nivel():
    st = jano_guardiao.estado_completo()
    assert st["meta"]["id"] == "jano" and len(st["slos"]) == 5
    r = maturidade_agentes.obter_maturidade_agente_completa("jano", forcar=True)
    assert r["total_metricas"] == 100 and len(r["dimensoes"]) == 10


def test_quadro_de_ramos_conta_ramos_linhas_e_aprovacoes(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    g = lambda *a: jano._git(repo, "-c", "user.name=t", "-c", "user.email=t@t", *a)  # noqa: E731
    g("init", "-q", "-b", "main")
    (repo / "a.py").write_text("1\n2\n")
    g("add", "-A"), g("commit", "-qm", "a"), g("branch", "qa"), g("switch", "-qc", "esteira/x")
    (repo / "b.py").write_text("1\n2\n3\n")
    g("add", "-A"), g("commit", "-qm", "b")
    monkeypatch.setattr(jano, "PROD", repo)
    monkeypatch.setattr(jano_guardiao, "historico", lambda: [{"status": "promovido"}, {"status": "conflito"}])
    r = jano_guardiao.quadro_de_ramos()
    assert (r["ramos_total"], r["qa_linhas"], r["qa_linhas_py"], r["aprovadas"], r["reprovadas"]) == (3, 2, 2, 1, 1)
    assert [(b["ramo"], b["commits"], b["somadas"]) for b in r["ramos_fora"]] == [("esteira/x", 1, 3)]
