"""28/12/2026 (Tártaro, família ssd_disco de ai_queue/perseu): a faxina do SSD travava quando o Zeus não respondia.
Sem juiz no ar, `zeus_porta.pode` nega; `_modelos_reserva`/`_modelos_parados` não apagavam nada, `garantir_download`
falhava e o pull do Investigador (qwen2.5vl:3b) virava erro crítica repetida ("faxina do SSD não conseguiu liberar
espaço suficiente"). A faxina pode apagar modelo sempre (Felipe, 02/12/2026): sem resposta do Zeus ela não para;
só um juiz que responde negando barra."""
from gateway import disco


def test_faxina_apaga_modelo_sem_resposta_do_zeus(monkeypatch):
    from gateway import zeus_ordem
    monkeypatch.setattr(zeus_ordem, "perguntar",
                        lambda agente, pergunta: {"aprova": False, "porque": "NAO SEI: nenhum juiz respondeu",
                                                  "quem": "ninguem"})
    assert disco._zeus_autoriza_faxina("limpar disco: apagar modelo de reserva") is True


def test_faxina_para_so_quando_zeus_responde_negando(monkeypatch):
    from gateway import zeus_ordem
    monkeypatch.setattr(zeus_ordem, "perguntar",
                        lambda agente, pergunta: {"aprova": False, "porque": "não apague agora", "quem": "haiku"})
    assert disco._zeus_autoriza_faxina("limpar disco: apagar modelo parado") is False
    monkeypatch.setattr(zeus_ordem, "perguntar",
                        lambda agente, pergunta: (_ for _ in ()).throw(RuntimeError("fora")))
    assert disco._zeus_autoriza_faxina("limpar disco: apagar modelo de reserva") is True