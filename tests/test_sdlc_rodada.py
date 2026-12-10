from gateway import db, sdlc_agente


class J:
    def __init__(self):
        self.mov = []

    def mover(self, k, st):
        self.mov.append((k, st))

    def comentar(self, k, t):
        pass

    def tirar_label(self, k, l):
        pass


def test_pula_o_primeiro_e_roda_o_segundo(tmp_path, monkeypatch):
    (tmp_path / "s.md").write_text("x")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path if app == "boa" else tmp_path / "nada")
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: {"status": "falhou", "voltas": 1, "diff": "", "motivo": "x"})
    cards = [{"key": "KAN-1", "app": "ruim", "spec": "s.md"}, {"key": "KAN-2", "app": "boa", "spec": "s.md"}]
    j = J()
    assert sdlc_agente._rodada(j, cards=lambda: cards)["key"] == "KAN-2"
    assert ("KAN-1", "Em andamento") not in j.mov
    r = db.kv_get("sdlc_ultima_rodada")
    assert r["pulados"] == ["KAN-1"] and r["escolhido"] == "KAN-2" and r["cards"] == ["KAN-1", "KAN-2"]


def test_rodada_vazia_deixa_rastro():
    assert sdlc_agente._rodada(J(), cards=lambda: []) is None
    assert db.kv_get("sdlc_ultima_rodada")["cards"] == []
