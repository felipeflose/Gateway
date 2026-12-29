from gateway import arena_prometeu, disco, hestia, tartaro, zeus_porta


def _p(nome, gb, nota):
    return {"model": nome, "size_gb": gb, "aptidao": "liberado", "funcoes": {"codigo_patch": {"nota_pct": nota, "latencia_s": 1}}}


def test_prateleira_e_o_melhor_aprovado_de_cada_nivel(monkeypatch):
    monkeypatch.setattr(arena_prometeu, "_placar_unificado", lambda *a, **k: [
        _p("fraco:2b", 2, 50), _p("pleno:8b", 5, 67), _p("pior:7b", 5, 62), _p("senior:14b", 8, 80), _p("banido:14b", 8, 100)])
    monkeypatch.setattr(tartaro, "modelos_no_tartaro", lambda **k: [{"model": "banido:14b"}])
    assert disco.prateleira() == {"pleno:8b", "senior:14b"}
    assert disco.motivo_para_ficar("pleno:8b")


def test_baixar_modelo_usa_a_reserva_menor(monkeypatch):
    alvos = []
    monkeypatch.setattr(disco, "garantir", lambda alvo, *a, **k: alvos.append(alvo) or {"ok": True})
    disco.garantir_download(5, motivo="baixar x:7b")
    disco.garantir_download(5, motivo="video")
    assert alvos == [5 + disco.RESERVA_MODELO_GB + 0.5, 5 + disco.RESERVA_GB + 0.5]


def test_hestia_repoe_o_que_falta(monkeypatch):
    baixados = []

    class Fila:
        def installed_models(self):
            return [{"name": "senior:14b"}]

        def pull(self, m):
            baixados.append(m)

    monkeypatch.setattr(disco, "prateleira", lambda: {"pleno:8b", "senior:14b"})
    monkeypatch.setattr(zeus_porta, "pode", lambda *a: True)
    assert hestia.repor_prateleira(Fila()) == ["pleno:8b"]
