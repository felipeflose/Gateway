"""Escrita no catálogo com o OpenMetadata desligado de propósito não é erro (Tártaro e Nêmesis não contam)."""
import httpx

from gateway import catalog, db, mnemosine


class _Fora:
    def request(self, *a, **k):
        raise httpx.ConnectError("sem OpenMetadata")


def _escreve(monkeypatch, de_proposito: bool) -> str:
    monkeypatch.setattr(catalog, "om", lambda: _Fora())
    monkeypatch.setattr(mnemosine, "desligado_de_proposito", lambda: de_proposito)
    code, _, _ = catalog.proxy({"name": "falador", "admin": True}, "PUT", "lineage", {}, b"{}")
    assert code == 503
    return db.one("SELECT status FROM audit_events WHERE module='catalog' AND action='om_write' ORDER BY id DESC")["status"]


def test_desligado_de_proposito_vira_aviso(monkeypatch):
    assert _escreve(monkeypatch, True) == "warn"


def test_queda_de_verdade_continua_erro(monkeypatch):
    assert _escreve(monkeypatch, False) == "error"


def test_openmetadata_parado_pelo_talos_conta_como_desligado_de_proposito(monkeypatch):
    db.kv_set("talos_apps_desligados", {"labels": ["com.flose.openmetadata"], "vazio_desde": None})
    assert mnemosine._parado_pelo_talos() is True
    monkeypatch.setattr(mnemosine, "desligado_de_proposito", mnemosine._parado_pelo_talos)
    parado = mnemosine.coletar_saude(om_override=(False, "connection refused"))
    assert parado["om_desligado"] is True
    slos = {x["id"]: x for x in mnemosine.slos_agente(parado)["slos"]}
    assert slos["om_online"]["severidade"] == "atencao"
    assert slos["cobertura_tabelas_om"]["ok"] is True
    assert "desligado de propósito" in slos["cobertura_tabelas_om"]["detalhe"]
    db.kv_set("talos_apps_desligados", None)
    assert mnemosine._parado_pelo_talos() is False


def test_mnemosine_fecha_delegacoes_sync_de_apps_ja_sincronizadas(monkeypatch):
    import json
    from gateway import atlas
    db.execute(
        "INSERT OR REPLACE INTO apps(name, manifest, status, catalog_synced, created_at, updated_at) "
        "VALUES('pilulas', ?, 'active', 1, 0, 0)",
        (json.dumps({"name": "pilulas"}),),
    )
    d = atlas.criar_delegacao(
        alvo="mnemosine:sync:pilulas",
        titulo="Falha ao sincronizar 'pilulas' no OpenMetadata",
        acao_pedida="Verificar",
        app="pilulas",
        origem="mnemosine",
    )
    monkeypatch.setattr(mnemosine, "desligado_de_proposito", lambda: True)
    res = mnemosine.rodar_ciclo(om_override=(False, "connection refused"))
    assert res["ok"] is True
    row = db.one("SELECT status, resolucao FROM atlas_delegacoes WHERE delegacao_id=?", (d["delegacao_id"],))
    assert row and row["status"] == "concluida"
    assert "catalog_synced=1" in (row["resolucao"] or "")


def test_om_client_limpa_token_expirado_no_401_quando_relogin_falha():
    c = catalog.OMClient(base_url="http://127.0.0.1:8585/api/v1")
    c._token = "token-expirado"
    enviados = []

    class _Resp:
        def __init__(self, code):
            self.status_code = code

    class _FakeHTTP:
        def post(self, *a, **k):
            return _Resp(500)

        def request(self, method, url, **k):
            enviados.append(dict(k.get("headers") or {}))
            return _Resp(401)

    c._http = _FakeHTTP()
    r = c.request("GET", "/services/pipelineServices")
    assert r.status_code == 401
    assert c._token is None
    assert enviados[0].get("Authorization") == "Bearer token-expirado"
    assert "Authorization" not in enviados[1]
