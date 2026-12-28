"""Sócrates provocador: a alfinetada endurece com os dias em que o indicador segue fora da meta."""
import pytest

from gateway import socrates_ironia as si

P = "👑 Olimpo, por que 'Swap' está em 6.1 (meta <= 4.5)?"


@pytest.mark.parametrize("dias, trecho", [
    (0, "Então prove."), (0.99, "Então prove."),
    (1, "O que mudou desde ontem?"), (2.9, "O que mudou desde ontem?"),
    (3, "sabe consertar ou só sabe prometer?"), (6.9, "sabe consertar ou só sabe prometer?"),
    (7, "Qual das duas?"), (90, "Qual das duas?"),
])
def test_grau_pelos_dias(dias, trecho):
    r = si.alfinetar(P, "hermes", dias)
    assert trecho in r and r.endswith(" " + P)
    assert sum(t in r for t in ("Então prove.", "desde ontem?", "só sabe prometer?", "Qual das duas?")) == 1


def test_cita_o_responsavel_e_cabe():
    for dias in (1, 3, 7):
        r = si.alfinetar(P, "hermes", dias)
        assert "hermes" in r and len(r) - len(P) <= 130


def test_mesmo_grau_mesmo_texto():
    # a Cura agrupa as queixas pelo texto: número que muda a cada ciclo quebraria o agrupamento
    assert si.alfinetar(P, "hermes", 7.1) == si.alfinetar(P, "hermes", 30)


def test_desde_quando_guarda_a_primeira_vez_e_esquece_quem_melhorou():
    antes = {"a": 10.0, "b": 20.0}
    assert si.desde_quando(antes, ["a", "c"], 99.0) == {"a": 10.0, "c": 99.0}
    assert antes == {"a": 10.0, "b": 20.0}


def test_desde_quando_sem_historico():
    assert si.desde_quando(None, ["a"], 5.0) == {"a": 5.0}
    assert si.desde_quando({"a": 1.0}, [], 5.0) == {}
