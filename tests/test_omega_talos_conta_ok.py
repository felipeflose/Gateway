"""Serviço que o Talos desligou de propósito não derruba a nota; queda fora disso continua derrubando (29/12/2026)."""
from gateway import argos, db, talos_apps

OM = "com.flose.openmetadata"


def _desligar(*labels):
    db.kv_set(talos_apps.CHAVE, {"labels": list(labels)})


def test_so_o_que_o_talos_anotou_conta_como_desligado_de_proposito():
    assert not talos_apps.desligado(OM)
    _desligar(OM)
    assert talos_apps.desligado(OM) and not talos_apps.desligado("com.flose.falador")
    db.kv_set(talos_apps.CHAVE, None)
    assert not talos_apps.desligado(OM) and not talos_apps.desligado(None)


def _app(running):
    return {"name": "falador", "status": "active", "running": running, "intent_stop": False,
            "processes": [{"label": "com.flose.falador", "running": running}]}


def test_argos_nao_da_por_parada_a_app_que_o_talos_desligou():
    fora = argos.coletar_saude(apps_override=[_app(False)])
    assert fora["apps_paradas"] == ["falador"] and fora["procs_ok"] == 0
    _desligar("com.flose.falador")
    ok = argos.coletar_saude(apps_override=[_app(False)])
    assert ok["apps_paradas"] == [] and ok["procs_ok"] == ok["procs_total"] == 1 and ok["apps_online"] == 1
    assert ok["pelo_talos"] == ["com.flose.falador"]


def test_investigador_desligado_pelo_talos_nao_conta_como_offline(monkeypatch):
    from gateway import maturidade_semideuses
    from gateway.maturidade import investigador

    monkeypatch.setattr(investigador, "porta_aberta", lambda *a, **k: False)
    db.execute("INSERT OR REPLACE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, ?, 1, 1)",
               ("investigador", "{}", "active"))
    maturidade_semideuses.limpar_cache()
    _desligar("com.flose.investigador", "com.flose.investigador-painel")
    r = maturidade_semideuses.calcular_maturidade_app("investigador", forcar=True, persistir=False,
                                                      snap_procs={"apps": []}, snap_demeter={"bancos": []})
    texto = str(r)
    assert texto.count("desligado pelo Talos") >= 2
