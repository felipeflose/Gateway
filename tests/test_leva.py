import pytest

from gateway import db, horai, leva

CARDS = [{"key": f"KAN-{n}"} for n in range(1, 6)]


@pytest.fixture(autouse=True)
def sem_trava_da_horai(monkeypatch):
    """Os testes abaixo cobrem a escolha do Zeus; a trava por janela tem teste próprio."""
    monkeypatch.setattr(horai, "CODADOS", {})


def _partida(monkeypatch, quando):
    monkeypatch.setattr(leva, "partida", lambda: quando)


def test_so_vai_quem_o_zeus_aprovou_na_partida(monkeypatch):
    _partida(monkeypatch, 1000)
    pedidos = []
    monkeypatch.setattr(leva, "_perguntar", lambda m: pedidos.append(m) or {"quantos": 2, "porque": "cabem 2", "quem": "haiku"})
    db.kv_set("sdlc_execucoes", [])
    assert leva.embarcar(CARDS, agora=1100) == CARDS
    novo = [{"key": "KAN-9"}, *CARDS]
    assert leva.embarcar(novo, agora=1200) == novo and len(pedidos) == 1            # a cota é pedida uma vez por partida
    assert leva.embarcar(CARDS, agora=1000 + leva.JANELA_S + 1) == CARDS            # o relógio não corta
    assert db.kv_get(leva.KV)["cards"] == ["KAN-1", "KAN-2"]


def test_sem_agenda_ou_com_ela_parada_ninguem_fica_preso(monkeypatch):
    _partida(monkeypatch, 0)
    assert leva.embarcar(CARDS, agora=5000) == CARDS
    _partida(monkeypatch, 1000)
    assert leva.embarcar(CARDS, agora=1000 + leva.AGENDA_MORTA_S + 1) == CARDS


def test_escada_calada_vale_o_que_cabe_na_janela(monkeypatch):
    from gateway import zeus_haiku
    monkeypatch.setattr(zeus_haiku, "LIGADOS", ())
    assert leva._perguntar({"cabem_em_30_min": 2})["quantos"] == 2


def test_o_zeus_escolhe_o_tempo_de_cada_ilha(monkeypatch):
    from gateway import limentino, zeus_haiku
    _partida(monkeypatch, 1000)
    monkeypatch.setattr(zeus_haiku, "LIGADOS", ("haiku",))
    monkeypatch.setitem(zeus_haiku.JUIZES, "haiku", lambda t, a: {"quantos": 3, "minutos_dev": 45, "minutos_qa": 999, "porque": "fila vazia"})
    db.kv_set("sdlc_execucoes", [])
    assert leva.embarcar(CARDS, agora=1100) == CARDS and db.kv_get(leva.KV)["quantos"] == 3
    assert leva.segundos("dev") == 45 * 60 and leva.segundos("qa") == leva.MINUTOS[1] * 60
    assert limentino._prazo("dev", {"usos": {"agenda": 1}})["usos"]["agenda"] == 1000 + 45 * 60


def test_so_conta_o_que_foi_codado(monkeypatch):
    _partida(monkeypatch, 1000)
    monkeypatch.setattr(leva, "_perguntar", lambda m: {"quantos": 3, "porque": "x", "quem": "haiku"})
    erros = [{"key": f"E{i}", "status": s, "fim": 1050} for i, s in enumerate(("falhou", "infra_adiada", "reprovado", "falhou_suite"))]
    codados = [{"key": "A", "status": "aprovado", "fim": 1060}, {"key": "B", "status": "aplicado", "fim": 1070},
               {"key": "Z", "status": "aplicado", "fim": 900}]          # de antes da partida: não conta
    db.kv_set("sdlc_execucoes", erros + codados)
    assert leva.embarcar(CARDS, agora=1100) == CARDS
    db.kv_set("sdlc_execucoes", erros + codados + [{"key": "C", "status": "aprovado", "fim": 1080}])
    assert leva.embarcar(CARDS, agora=1200) == []
    db.kv_set("sdlc_execucoes", [])


def test_a_janela_vence_na_hora(monkeypatch):
    monkeypatch.setattr(leva, "PRAZO_CORTA", True)
    monkeypatch.setattr(leva, "partida", lambda: 1000)
    db.kv_set(leva.KV, {"partida": 1000, "minutos_dev": 20, "cards": []})
    assert not leva.fechou(1000 + 19 * 60) and leva.fechou(1000 + 21 * 60)
    assert not leva.fechou(1000 + leva.AGENDA_MORTA_S + 1)


def test_dreno_horai_amplia_leva_so_fora_do_dia(monkeypatch):
    from gateway import zeus_haiku
    muitos = [{"key": f"KAN-{n}"} for n in range(1, 25)]
    _partida(monkeypatch, 1000)

    # Dia (seg-sex): mantém conservador (MAXIMO=10, janela 30 min)
    monkeypatch.setattr(leva, "_janela_horai", lambda agora=None: "Dia")
    monkeypatch.setattr(leva, "_modo_calor_ativo", lambda: False)
    monkeypatch.setattr(zeus_haiku, "LIGADOS", ("haiku",))
    monkeypatch.setitem(zeus_haiku.JUIZES, "haiku", lambda t, a: {"quantos": 18, "minutos_dev": 45, "minutos_qa": 45, "porque": "tudo"})
    db.kv_set("sdlc_execucoes", [])
    leva.embarcar(muitos, agora=1100)
    assert db.kv_get(leva.KV)["quantos"] == leva.MAXIMO

    # Fim de semana sem calor: janela 45 min, teto 20, mas mantém estimativa local (15 min/card)
    db.kv_set(leva.KV, None)
    monkeypatch.setattr(leva, "_janela_horai", lambda agora=None: "Fim de semana")
    leva.embarcar(muitos, agora=1100)
    assert db.kv_get(leva.KV)["quantos"] == 18

    monkeypatch.setattr(zeus_haiku, "LIGADOS", ())
    m_local = leva._medidas(100, agora=1100)
    assert m_local["dreno_horai"] is True and m_local["modo_calor"] is False and m_local["minutos_por_card"] == 15

    # Com modo calor ativo (Talos fechou Ollama): estima ritmo do agy (~4 min/card -> >= 10 cards na janela)
    monkeypatch.setattr(leva, "_modo_calor_ativo", lambda: True)
    m_calor = leva._medidas(100, agora=1100)
    assert m_calor["modo_calor"] is True and m_calor["cabem_na_janela"] >= 10
    r = leva._perguntar(m_calor)
    assert r["minutos_dev"] == 45 and r["quantos"] == m_calor["cabem_na_janela"]


def test_modo_calor_nao_bloqueia_agy_por_agenda_dev_expirada(monkeypatch):
    _partida(monkeypatch, 1000)
    monkeypatch.setattr(leva, "_modo_calor_ativo", lambda: True)
    monkeypatch.setattr(leva, "PRAZO_CORTA", True)
    # 50 min depois da partida (> 30 min): sem calor fecharia, mas em modo calor (agy na nuvem) segue liberado
    assert leva.fechou(1000 + 50 * 60) is False
    assert leva.embarcar(CARDS, agora=1000 + 50 * 60) == CARDS


def test_a_janela_da_horai_manda_na_trava(monkeypatch):
    monkeypatch.setattr(horai, "CODADOS", {"Dia": 3, "Noite": 20})
    monkeypatch.setattr(leva, "_perguntar", lambda m: {"quantos": 2, "porque": "x", "quem": "haiku"})
    _partida(monkeypatch, 1000)
    for nome, n in (("Dia", 3), ("Noite", 20)):
        db.kv_set(leva.KV, None)
        db.kv_set("sdlc_execucoes", [])
        monkeypatch.setattr(leva, "_janela_horai", lambda agora=None: nome)
        leva.embarcar(CARDS, agora=1100)
        assert db.kv_get(leva.KV)["quantos"] == n
