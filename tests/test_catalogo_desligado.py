"""OpenMetadata desligado de propósito (22/12/2026, poupar memória do Mac) não é falha."""
import pytest

from gateway import atlas, mnemosine


@pytest.mark.parametrize("desligado,delegacoes", [(True, 0), (False, 1)])
def test_so_abre_delegacao_se_caiu_sem_querer(monkeypatch, desligado, delegacoes):
    pedidos = []
    monkeypatch.setattr(mnemosine, "desligado_de_proposito", lambda: desligado)
    monkeypatch.setattr(atlas, "criar_delegacao", lambda **k: pedidos.append(k) or {"delegacao_id": "d1", "duplicada": True})
    mnemosine.rodar_ciclo(om_override=(False, "connection refused"))
    assert len(pedidos) == delegacoes


def test_slo_do_catalogo_desligado_nao_e_critico(monkeypatch):
    monkeypatch.setattr(mnemosine, "desligado_de_proposito", lambda: True)
    ligado = mnemosine.coletar_saude(om_override=(True, "2.0.8"))
    assert ligado["om_desligado"] is False
    parado = mnemosine.coletar_saude(om_override=(False, ""))
    slo = next(x for x in mnemosine.slos_agente(parado)["slos"] if x["id"] == "om_online")
    assert slo["ok"] is False and slo["severidade"] == "atencao"
