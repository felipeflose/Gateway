"""Talos mostra a temperatura de cada modelo (Felipe, 24/12/2026)."""
from gateway import talos


def test_agrupa_por_modelo_do_mais_quente_ao_mais_frio():
    linhas = talos.por_modelo([{"modelo": "a", "temp_c": 70}, {"modelo": "b", "temp_c": 90}, {"modelo": "b", "temp_c": 80},
                               {"modelo": None, "temp_c": 60}, {"modelo": "a", "temp_c": None}])
    assert [x["modelo"] for x in linhas] == ["b", "a", "nenhum na fila"]
    assert linhas[0] == {"modelo": "b", "minutos": 2, "media_c": 85.0, "pico_c": 90, "quente_pct": 50}
    assert linhas[1]["minutos"] == 1


def test_sem_leitura_de_temperatura_nao_inventa_linha():
    assert talos.por_modelo([{"modelo": "a", "temp_c": None}]) == []
