import pytest

import pytest

from gateway import janela

H = 3600 * 1000        # uma hora cheia


def _ligar(monkeypatch, duracoes=None):
    monkeypatch.setenv("JANELA_INTERVALO_S", "3600")
    monkeypatch.setenv("JANELA_LARGURA_S", "900")
    kv = {janela.KV: duracoes or {}}
    monkeypatch.setattr(janela.db, "kv_get", lambda k: kv.get(k))
    monkeypatch.setattr(janela.db, "kv_set", kv.__setitem__)
    return kv


@pytest.fixture(autouse=True)
def regra_antiga_ligada(monkeypatch):
    """Os testes abaixo cobrem o p90 contra o vão; a esteira sem ele tem teste próprio."""
    monkeypatch.setattr(janela, "ESTEIRA_ESPERA_VAO", True)


def test_abre_na_hora_cheia(monkeypatch):
    _ligar(monkeypatch)
    assert janela.aberta(H) and janela.aberta(H + 899) and not janela.aberta(H + 900)
    assert janela.proxima(H + 900) == H + 3600


def test_so_comeca_o_que_cabe(monkeypatch):
    _ligar(monkeypatch, {"esteira": [1500]})
    assert janela.cabe("esteira", H + 2000)          # faltam 1600 s
    assert not janela.cabe("esteira", H + 2200)      # faltam 1400 s
    assert not janela.cabe("esteira", H + 10)        # janela aberta: ninguém começa


def test_trabalho_maior_que_o_vao_comeca_depois_da_janela(monkeypatch):
    _ligar(monkeypatch, {"esteira": [9000]})
    assert janela.cabe("esteira", H + 901) and not janela.cabe("esteira", H + 1500)


def test_guardar_marca_ocupado_e_anota_o_tempo(monkeypatch):
    kv = _ligar(monkeypatch)
    relogio = [H + 1000.0]
    monkeypatch.setattr(janela.time, "time", lambda: relogio[0])
    vistos = []

    def rodada():
        vistos.extend(janela.ocupado())
        relogio[0] += 300
        return "feito"

    assert janela.guardar("atlas", rodada)() == "feito"
    assert vistos == ["atlas"] and janela.ocupado() == [] and kv[janela.KV]["atlas"] == [300]
    relogio[0] = H + 3600
    assert janela.guardar("atlas", rodada, "fora")() == "fora"


def test_jano_so_entrega_com_a_janela_aberta(monkeypatch, tmp_path):
    from gateway import jano, limentino
    monkeypatch.setattr(jano, "PROD", tmp_path)
    (jano._pasta() / "fila" / "a.json").write_text('{"ramo": "a", "card": ""}', encoding="utf-8")
    entregues = []
    monkeypatch.setattr(limentino, "agendar", lambda *a: None)
    monkeypatch.setattr(jano, "entregar", lambda ramo, **k: entregues.append(ramo) or {"status": "promovido"})
    monkeypatch.setattr(jano.janela, "aberta", lambda *a: False)
    assert jano.processar() == 0 and entregues == []
    monkeypatch.setattr(jano.janela, "aberta", lambda *a: True)
    assert jano.processar() == 1 and entregues == ["a"]


def test_agenda_mostra_a_janela_de_agora_e_as_proximas(monkeypatch):
    _ligar(monkeypatch)
    a = janela.agenda(H + 420, 2)
    assert a["aberta"] and a["horarios"] == [{"abre": H, "fecha": H + 900}, {"abre": H + 3600, "fecha": H + 4500}]
    assert janela.agenda(H + 1000, 1)["horarios"] == [{"abre": H + 3600, "fecha": H + 4500}]


def test_modo_calor_usa_historico_proprio_esteira_agy(monkeypatch):
    kv = _ligar(monkeypatch, {"esteira": [1872]})
    # Sem modo calor: faltando 10 min (600 s), local de 31 min não cabe
    assert not janela.cabe("esteira", H + 3000)
    # Com modo calor ativo: usa esteira_agy (padrão 240 s) e cabe folgado faltando 10 min!
    kv["talos_modo_calor"] = {"ativo": True}
    assert janela.prevista("esteira") == janela.PADRAO_AGY_S
    assert janela.cabe("esteira", H + 3000)
    janela.registrar("esteira", 120)
    assert kv[janela.KV]["esteira_agy"] == [120] and kv[janela.KV]["esteira"] == [1872]


def test_esteira_so_segura_com_entrega_na_fila_do_jano(monkeypatch):
    _ligar(monkeypatch, {"esteira": [9000]})
    monkeypatch.setattr(janela, "ESTEIRA_ESPERA_VAO", False)
    monkeypatch.setattr(janela, "_jano_tem_fila", lambda: False)
    assert janela.cabe("esteira", H + 10) and janela.cabe("esteira", H + 3500)
    monkeypatch.setattr(janela, "_jano_tem_fila", lambda: True)
    assert not janela.cabe("esteira", H + 10) and janela.cabe("esteira", H + 3500)
