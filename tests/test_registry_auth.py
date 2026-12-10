import pytest

from gateway import registry
from tests.conftest import GROUP, manifest


def test_register_issues_token_once_and_hashes():
    app, token = registry.register(manifest())
    assert token.startswith("gw_demo_")
    assert registry.app_for_token(token)["name"] == "demo"
    app2, token2 = registry.register(manifest(description="nova"))
    assert token2 is None
    assert app2["manifest"]["description"] == "nova"
    assert registry.app_for_token(token)["name"] == "demo"  # token antigo segue válido


def test_rotate_invalidates_old_token():
    _, token = registry.register(manifest())
    new = registry.rotate("demo")
    assert registry.app_for_token(token) is None
    assert registry.app_for_token(new)["name"] == "demo"


def test_manifest_defaults_group_expands():
    app, _ = registry.register(manifest())
    wa = app["manifest"]["whatsapp"]
    assert wa["send_to"] == [GROUP]
    assert wa["receive_from"] == [GROUP]
    assert app["manifest"]["catalog"]["om_prefixes"] == ["demo"]


@pytest.mark.parametrize("bad", [
    {"name": "X"}, {"name": "admin", "description": "a", "owner": "b"},
    {"name": "ok", "owner": "b"},
    {"name": "ok", "description": "a", "owner": "b", "whatsapp": {"group": "nao-e-jid"}},
    {"name": "ok", "description": "a", "owner": "b", "whatsapp": {"webhook": "http://example.com/x"}},
    {"name": "ok", "description": "a", "owner": "b", "ai": {"priority": 9}},
])
def test_invalid_manifests(bad):
    with pytest.raises(registry.ManifestError):
        registry.validate_manifest(bad)


def test_rate_limit_window():
    assert all(registry.rate_ok("k", 3) for _ in range(3))
    assert not registry.rate_ok("k", 3)


def test_logs_da_app_com_segredos_mascarados(tmp_path):
    from gateway import procs
    log = tmp_path / "app.log"
    log.write_text("linha 1\nAuthorization: Bearer abcdefghijklmnop\nGATEWAY_TOKEN=gw_demo_XYZsecret123456\nok fim\n")
    registry.register(manifest("logapp", repo_path=str(tmp_path), logs=["app.log"]))
    r = procs.app_logs("logapp", 50)
    assert r["ok"]
    texto = "\n".join(r["logs"][0]["linhas"])
    assert "linha 1" in texto and "ok fim" in texto
    assert "abcdefghijklmnop" not in texto and "XYZsecret123456" not in texto
    assert procs.app_logs("nao-existe")["ok"] is False
