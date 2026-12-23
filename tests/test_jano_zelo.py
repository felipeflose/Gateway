from gateway import jano, jano_zelo


def test_jano_refaz_o_que_caiu_a_toa_e_so_apaga_ramo_incorporado(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    g = lambda *a: jano._git(repo, "-c", "user.name=t", "-c", "user.email=t@t", *a)  # noqa: E731
    g("init", "-q", "-b", "main")
    (repo / "a").write_text("1\n")
    g("add", "-A"), g("commit", "-qm", "a"), g("branch", "qa"), g("branch", "velho"), g("branch", "na/fila")
    g("switch", "-qc", "claude/novo")
    (repo / "b").write_text("2\n")
    g("add", "-A"), g("commit", "-qm", "b"), g("switch", "-q", "main")
    monkeypatch.setattr(jano, "PROD", repo)
    pedidos = []
    monkeypatch.setattr(jano, "pedir", lambda ramo, card="": pedidos.append(ramo))
    queda = {"ramo": "claude/novo", "status": "revertido", "motivo": "a prod não avançou", "quando": 100}
    assert jano_zelo.refazer([queda], 200) == ["claude/novo"]
    assert jano_zelo.refazer([queda] * 5, 200) == []                                   # desiste depois de 5
    assert jano_zelo.refazer([queda, {**queda, "status": "reprovado_qa"}], 200) == []  # reprovado não insiste
    assert pedidos == ["claude/novo"]
    assert jano_zelo.limpar({"na/fila"}) == ["velho"]
    assert set(g("branch", "--format=%(refname:short)").stdout.split()) == {"main", "qa", "na/fila", "claude/novo"}
