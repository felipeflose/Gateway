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
