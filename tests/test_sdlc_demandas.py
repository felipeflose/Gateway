from pathlib import Path

from gateway import db, sdlc_agente
from gateway.sdlc import SdlcErro


class J:
    def mover(self, k, st):
        pass

    def comentar(self, k, t):
        pass

    def tirar_label(self, k, l):
        pass


def test_rodada_guarda_demandas_com_situacao(tmp_path, monkeypatch):
    (tmp_path / "s.md").write_text("x")

    def pasta(app):
        if app == "sem":
            raise SdlcErro("app sem sem bloco sdlc no manifesto")
        return tmp_path

    monkeypatch.setattr(sdlc_agente, "_pasta", pasta)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: {"status": "falhou", "voltas": 1, "diff": "", "motivo": "x"})
    cards = [{"key": "KAN-0", "erro": "falta app"},
             {"key": "KAN-1", "app": "sem", "spec": "s.md"},
             {"key": "KAN-2", "app": "boa", "spec": "nao.md"},
             {"key": "KAN-3", "app": "boa", "spec": "s.md"},
             {"key": "KAN-4", "app": "boa", "spec": "s.md"}]
    sdlc_agente._rodada(J(), cards=lambda: cards)
    d = {x["key"]: x["situacao"] for x in db.kv_get("sdlc_ultima_rodada")["demandas"]}
    assert d["KAN-0"] == "card incompleto: falta app"
    assert d["KAN-1"] == "pulado: app sem sem bloco sdlc no manifesto"
    assert d["KAN-2"].startswith("pulado: spec nao.md não existe")
    assert d["KAN-3"] == "escolhido" and d["KAN-4"] == "na fila"


def test_tela_mostra_demandas():
    t = (Path(__file__).resolve().parent.parent / "gateway/static/esteira.html").read_text()
    assert 'id="demandas"' in t and "u.demandas" in t and "esc(d.situacao)" in t
    assert 'id="esteira"' in t and t.count("setInterval(fetchStatus, 5000);") == 1
