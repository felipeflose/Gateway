"""O que o Zeus não sabe, ele passa ao dono do assunto (Felipe, 24/12/2026)."""
import pytest

from gateway import zeus_delega as z


@pytest.mark.parametrize("pergunta,dono", [
    ("posso tirar a label do card KAN-1?", "odisseu"), ("os cards estão repetidos", "odisseu"),
    ("o swap subiu, paro o vídeo?", "talos"), ("a memória está no fim", "talos"), ("a temperatura passou de 90", "talos"),
    ("posso limpar a fila?", "cerbero"), ("reinicio o processo parado?", "cerbero"),
    ("qual modelo eu uso?", "prometeu"),
    ("trocar a porta", None), ("apagar o card KAN-1", None), ("posso excluir o modelo?", None), ("deleto a fila?", None),
])
def test_dono(pergunta, dono):
    assert z.dono(pergunta) == dono


def responde(texto, ok=True):
    chamadas = []

    def pedir(agente, prompt, titulo):
        chamadas.append((agente, prompt))
        return {"ok": ok, "response": texto}
    return pedir, chamadas


def test_o_dono_decide_pela_voz_dele():
    pedir, chamadas = responde('Claro: {"aprova": true, "porque": "pode, fica o mais novo"}')
    r = z.decidir("argos", "posso mexer no card?", pedir=pedir)
    assert r == {"aprova": True, "porque": "pode, fica o mais novo", "quem": "odisseu"}
    agente, prompt = chamadas[0]
    assert agente == "zeus" and "odisseu" in prompt and "argos" in prompt and "posso mexer no card?" in prompt


@pytest.mark.parametrize("texto,ok", [('{"aprova": true, "porque": "NAO SEI: falta dado"}', True), ("talvez", True),
                                      ('{"aprova": "sim"}', True), ('{"aprova": true, "porque": "x"}', False)])
def test_dono_que_nao_sabe_devolve_none(texto, ok):
    assert z.decidir("argos", "posso mexer no card?", pedir=responde(texto, ok)[0]) is None


def test_sem_dono_ou_dono_perguntando_de_si_nao_chama():
    pedir, chamadas = responde('{"aprova": true, "porque": "x"}')
    assert z.decidir("argos", "trocar a porta", pedir=pedir) is None
    assert z.decidir("odisseu", "posso mexer no card?", pedir=pedir) is None
    assert chamadas == []
