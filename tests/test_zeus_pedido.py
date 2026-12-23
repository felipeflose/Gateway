"""O agente pede prioridade ao Zeus: o pedido fica guardado com motivo e prazo."""
import pytest

from gateway import zeus_pedido as zp


def test_pedir_guarda_motivo_e_prazo():
    p = zp.pedir("prometeu", " faltam provas ", agora=1000.0)
    assert p == {"motivo": "faltam provas", "ate": 1000.0 + 6 * 3600}
    assert zp.vigente("prometeu", agora=2000.0) == p
    assert zp.vigente("atlas", agora=2000.0) is None


def test_pedido_vence_sozinho():
    zp.pedir("prometeu", "faltam provas", agora=1000.0)
    assert zp.vigente("prometeu", agora=1000.0 + 6 * 3600) is None


def test_pedido_novo_renova_e_nao_apaga_o_dos_outros():
    zp.pedir("prometeu", "um", agora=1000.0)
    zp.pedir("atlas", "dois", agora=1000.0)
    zp.pedir("prometeu", "tres", agora=5000.0)
    assert zp.vigente("prometeu", agora=6000.0) == {"motivo": "tres", "ate": 5000.0 + 6 * 3600}
    assert zp.vigente("atlas", agora=6000.0)["motivo"] == "dois"


@pytest.mark.parametrize("motivo", ["", "   ", None])
def test_sem_motivo_nao_vale(motivo):
    with pytest.raises(ValueError):
        zp.pedir("prometeu", motivo, agora=1000.0)
    assert zp.vigente("prometeu", agora=1001.0) is None


def test_banco_com_erro_nao_para_a_fila(monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("banco fora")
    monkeypatch.setattr(zp.db, "kv_get", quebra)
    assert zp.vigente("prometeu") is None


@pytest.mark.parametrize("texto,agente", [
    ("Zeus, as provas do Prometeu podem passar na frente da esteira na fila até as LLMs estarem testadas?", "prometeu"),
    ("Zeus, a esteira precisa de prioridade", "atlas"),
    ("zeus, dê prioridade ao Perseu porque o vídeo está parado", "investigador"),
    ("Zeus, prioridade para a Héstia", "hestia"),
    ("Prometeu, rode a arena", None),
    ("quero prioridade para o Prometeu", None),
    ("Zeus, como está o Prometeu?", None),
    ("Zeus, preciso de prioridade", None),
    ("Zeus, tire a prioridade do Prometeu", None),
    ("Zeus, por que o Prometeu tem prioridade?", None),
    ("", None),
    (None, None),
])
def test_agente_do_texto(texto, agente):
    assert zp.agente_do_texto(texto) == agente
