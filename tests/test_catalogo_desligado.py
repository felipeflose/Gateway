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
    slo = next(x for x in mnemosine.slos_agente(parado)["slos"] if x["id"] == "om_online")
    assert slo["severidade"] == "atencao"
    db.kv_set("talos_apps_desligados", None)
    assert mnemosine._parado_pelo_talos() is False
