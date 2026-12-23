"""22/12/2026: o Prometeu baixava arma sem prova com a Arena ocupada; a Héstia apagava e ele baixava de novo."""
import pytest

from gateway import arena_prometeu, disco, prometeu
from tests.test_hestia_honesta import _prova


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


def test_arma_ja_provada_volta_mesmo_com_a_arena_ocupada(ronda):
    rodar, baixadas, _ = ronda
    _prova("nova:1b", list(arena_prometeu.FUNCOES))
    assert rodar([], ocupada=["outra:7b"]) == "instalando" and baixadas == ["nova:1b"]
