import anyio
import pytest

from gateway import main


class Parou(Exception):
    pass


def ligar(monkeypatch, ambiente):
    def parar():
        raise Parou()   # nenhum agente de verdade sobe no teste

    monkeypatch.setenv("GATEWAY_AMBIENTE", ambiente)
    monkeypatch.setattr(main.db, "conn", lambda: None)
    monkeypatch.setattr("gateway.talos.cadastrar", lambda: None)
    monkeypatch.setattr(main, "_q", lambda: None)
    monkeypatch.setattr(main.audit, "record", lambda *a, **k: None)
    monkeypatch.setattr(main.whatsapp, "start_delivery_worker", parar)

    async def f():
        main._startup()

    anyio.run(f)


@pytest.mark.parametrize("ambiente", ["qa", "dev"])
def test_fora_da_prod_nao_liga_agentes_nem_whatsapp(monkeypatch, ambiente):
    ligar(monkeypatch, ambiente)


def test_prod_continua_ligando(monkeypatch):
    with pytest.raises(Parou):
        ligar(monkeypatch, "prod")
