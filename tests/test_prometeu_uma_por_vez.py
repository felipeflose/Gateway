"""22/12/2026: o Prometeu baixava arma sem prova com a Arena ocupada; a Héstia apagava e ele baixava de novo."""
import pytest

from gateway import arena_prometeu, db, disco, garimpo, prometeu, zeus
from tests.test_hestia_honesta import _Fila, _prova


@pytest.fixture
def ronda(monkeypatch):
    monkeypatch.setattr(prometeu, "ARSENAL_ESSENCIAL", (("nova:1b", "juiz_kpi", 0.4),))
    baixadas, provadas = [], []

    def rodar(instalados, ocupada=()):
        monkeypatch.setattr(arena_prometeu, "provando_agora", lambda: set(ocupada))
        return prometeu.garantir_arsenal_autonomo(
            instalados_override=list(instalados), baixando_override=[], avaliar_fn=provadas.append,
            instalar_fn=lambda m, **k: baixadas.append(m) or {"ok": True, "status": "instalando"})["status"]
    return rodar, baixadas, provadas


def test_nao_baixa_arma_sem_prova_com_a_arena_ocupada(ronda):
    rodar, baixadas, _ = ronda
    _prova("pronta:7b", list(arena_prometeu.FUNCOES))
    assert rodar(["pronta:7b"], ocupada=["outra:7b"]) == "arena_em_andamento" and baixadas == []


def test_testa_a_instalada_antes_de_baixar_outra(ronda):
    rodar, baixadas, provadas = ronda
    assert rodar(["parada:7b"]) == "avaliando_arena"
    assert baixadas == [] and provadas == ["parada:7b"]


def test_com_a_arena_livre_baixa_e_ja_marca_para_a_prova(ronda):
    rodar, baixadas, _ = ronda
    _prova("pronta:7b", list(arena_prometeu.FUNCOES))
    assert rodar(["pronta:7b"]) == "instalando" and baixadas == ["nova:1b"]
    assert "nova:1b" in disco.fazendo_prova()                 # a Héstia não apaga antes do teste


def test_arma_ja_provada_volta_mesmo_com_a_arena_ocupada_se_for_a_melhor(ronda):
    rodar, baixadas, _ = ronda
    _prova("nova:1b", list(arena_prometeu.FUNCOES))
    assert rodar([], ocupada=["outra:7b"]) == "arena_em_andamento" and baixadas == []     # nota 50: não é a melhor
    db.execute("UPDATE prometeu_provas SET nota_pct=80")
    assert rodar([], ocupada=["outra:7b"]) == "instalando" and baixadas == ["nova:1b"]


class _FilaQ(_Fila):
    def delete_model(self, nome):                    # o Prometeu nunca força: pin e base continuam valendo
        return super().delete_model(nome)


def _notas(model, nota):
    _prova(model, list(arena_prometeu.FUNCOES))
    db.execute("UPDATE prometeu_provas SET nota_pct=? WHERE model=?", (nota, model))


def test_ex_campea_sai_e_nao_volta(monkeypatch):
    monkeypatch.setattr(arena_prometeu, "em_prova", lambda: set())
    monkeypatch.setattr(arena_prometeu, "provando_agora", lambda: set())
    _notas("boa:7b", 90)
    _notas("antiga:1b", 40)
    _notas("usada:3b", 30)
    _prova("metade:1b", list(arena_prometeu.FUNCOES)[:2])
    monkeypatch.setattr(zeus, "segura_no_ssd", lambda m: m == "usada:3b")
    q = _FilaQ([(m, 48) for m in ("boa:7b", "antiga:1b", "usada:3b", "metade:1b")])
    assert prometeu.aposentar_ex_campeas(q) == ["antiga:1b"] == q.apagados
    assert db.one("SELECT COUNT(*) n FROM prometeu_provas WHERE model='antiga:1b'")["n"] == 6     # as notas ficam
    assert "não é o melhor" in prometeu.nao_baixar("antiga:1b", ["boa:7b"])                       # e não é rebaixada


def test_o_ultimo_modelo_nunca_sai_por_nota_baixa(monkeypatch):
    monkeypatch.setattr(arena_prometeu, "em_prova", lambda: set())
    _notas("unica:7b", 20)
    q = _FilaQ([("unica:7b", 48)])
    assert garimpo.vale_manter("unica:7b") is None
    assert prometeu.aposentar_ex_campeas(q) == []
