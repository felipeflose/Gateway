from gateway import db, sdlc_caixa


def test_passar_guarda_o_estado_no_banco(tmp_path, monkeypatch):
    pasta = tmp_path / "app1"
    (pasta / "docs" / "specs" / "esteira").mkdir(parents=True)
    (pasta / "docs" / "specs" / "esteira" / "a.md").write_text("A")
    apps = [{"name": "app1", "manifest": {"name": "app1", "jira_epic": "KAN-9", "sdlc": {"pasta": str(pasta), "testes": "true"}}}]
    criados = []
    res = sdlc_caixa.passar(None, apps=apps, criar=lambda app, ep, cam: criados.append(app) or [{"key": "KAN-5"}])
    assert criados == ["app1"] and res[0]["cards"] == ["KAN-5"]
    assert len(db.kv_get("sdlc_specs_feitas")) == 1
    assert db.kv_get("sdlc_caixa_ultima")[0]["spec"] == "a.md"
    assert sdlc_caixa.passar(None, apps=apps, criar=lambda *x: 1 / 0) == []      # já feita: não cria de novo
    assert db.kv_get("sdlc_caixa_ultima")[0]["spec"] == "a.md"                   # rodada vazia não apaga o último
