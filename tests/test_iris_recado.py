"""O Zeus chama a Íris deixando um recado no Jira, label para-iris (Felipe, 24/12/2026)."""
from datetime import datetime

from gateway import iris_recado as r


def em(h, m=0):
    return datetime(2026, 12, 24, h, m).timestamp()


class Jira:
    def __init__(self, erro=None):
        self.cards, self.erro = [], erro

    def criar(self, epico, titulo, descricao, labels):
        if self.erro:
            raise self.erro
        self.cards.append((epico, titulo, descricao, labels))
        return f"KAN-{len(self.cards)}"


def test_cria_o_recado_no_formato_da_iris():
    j = Jira()
    assert r.chamar("argos", "trocar a porta", jira=j, agora=em(12)) == "KAN-1"
    epico, titulo, descricao, labels = j.cards[0]
    assert epico == "KAN-1" and titulo == "[ÍRIS] Pedido do Zeus: argos"
    for campo in ("Pedido:", "Contexto:", "Urgência: normal", "O que você espera de volta:", "trocar a porta", "Zeus libera argos"):
        assert campo in descricao
    assert labels == ["para-iris", "fora-da-fila"]


def test_um_recado_por_agente_por_hora():
    j = Jira()
    assert r.chamar("argos", "a", jira=j, agora=em(12)) == "KAN-1"
    assert r.chamar("argos", "b", jira=j, agora=em(12, 59)) == "KAN-1"
    assert r.chamar("hestia", "c", jira=j, agora=em(12, 1)) == "KAN-2"
    assert r.chamar("argos", "d", jira=j, agora=em(13)) == "KAN-3"


def test_fora_da_vigilia_da_iris_devolve_none():
    j = Jira()
    assert r.chamar("argos", "a", jira=j, agora=em(6, 29)) is None
    assert r.chamar("argos", "a", jira=j, agora=em(22)) is None
    assert j.cards == []
    assert r.chamar("argos", "a", jira=j, agora=em(6, 30)) == "KAN-1"


def test_jira_fora_devolve_none_e_pode_tentar_de_novo():
    assert r.chamar("argos", "a", jira=Jira(erro=OSError("fora")), agora=em(12)) is None
    assert r.chamar("argos", "a", jira=Jira(), agora=em(12, 1)) == "KAN-1"
