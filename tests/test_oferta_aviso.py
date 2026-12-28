"""Aviso de que falta IA para uma função: Tártaro, Olimpo e card, sem repetir no mesmo dia."""
from gateway import db, oferta_aviso as a

MOTIVO = "nenhuma IA instalada chegou a 75% em codigo_patch: a:7b fez 50.0%"


class Jira:
    def __init__(self, quebra=False):
        self.quebra, self.feitos = quebra, []

    def comentar(self, key, texto):
        if self.quebra:
            raise RuntimeError("Jira fora")
        self.feitos.append((key, texto))


def conversas():
    return db.query("SELECT * FROM olimpo_conversas WHERE destino='prometeu'")


def erros():
    return db.query("SELECT * FROM tartaro_erros WHERE origem='prometeu'")


def test_avisa_nos_tres_lugares_com_o_motivo():
    j = Jira()
    assert a.avisar("codigo_patch", MOTIVO, "atlas", card="KAN-10", jira=j, agora=1000.0) is True
    assert len(erros()) == 1 and MOTIVO in erros()[0]["erro_bruto"]
    assert len(conversas()) == 1 and MOTIVO in conversas()[0]["conteudo"] and "atlas" in conversas()[0]["conteudo"]
    assert j.feitos[0][0] == "KAN-10" and "ainda não temos IA" in j.feitos[0][1] and MOTIVO in j.feitos[0][1]


def test_nao_repete_no_mesmo_dia_e_volta_no_outro():
    j = Jira()
    a.avisar("codigo_patch", MOTIVO, "atlas", card="KAN-10", jira=j, agora=1000.0)
    assert a.avisar("codigo_patch", MOTIVO, "atlas", card="KAN-10", jira=j, agora=2000.0) is False
    assert len(j.feitos) == 1 and len(conversas()) == 1
    assert a.avisar("codigo_patch", MOTIVO, "atlas", card="KAN-10", jira=j, agora=1000.0 + 86400) is True
    assert len(j.feitos) == 2


def test_outro_card_tambem_recebe_o_aviso():
    j = Jira()
    a.avisar("codigo_patch", MOTIVO, "atlas", card="KAN-10", jira=j, agora=1000.0)
    assert a.avisar("codigo_patch", MOTIVO, "atlas", card="KAN-11", jira=j, agora=1000.0) is True
    assert [k for k, _ in j.feitos] == ["KAN-10", "KAN-11"]


def test_sem_card_nao_chama_o_jira():
    j = Jira()
    assert a.avisar("sql_dados", MOTIVO, "demeter", jira=j, agora=1000.0) is True
    assert j.feitos == [] and len(conversas()) == 1


def test_jira_fora_nao_derruba_o_aviso():
    assert a.avisar("codigo_patch", MOTIVO, "atlas", card="KAN-10", jira=Jira(quebra=True), agora=1000.0) is True
    assert len(conversas()) == 1


def test_acha_o_card_no_titulo():
    assert a.card_do_titulo("Parte 2 do KAN-3062: tela") == "KAN-3062"
    assert a.card_do_titulo("sem card") is None and a.card_do_titulo(None) is None
