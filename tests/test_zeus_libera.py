"""O Felipe responde no grupo e o agente fica liberado por 1 hora (24/12/2026)."""
from gateway import zeus_libera


def test_libera_vale_uma_hora_e_nega_tira():
    assert "argos" in zeus_libera.ouvir("Zeus libera Argos", agora=1000.0)
    assert zeus_libera.liberado("argos", agora=1000.0 + 3599) is True
    assert zeus_libera.liberado("argos", agora=1000.0 + 3601) is False
    zeus_libera.ouvir("zeus, libera argos", agora=5000.0)
    assert "argos" in zeus_libera.ouvir("Zeus nega argos", agora=5001.0)
    assert zeus_libera.liberado("argos", agora=5002.0) is False


def test_conversa_comum_nao_e_ordem():
    for texto in ("Zeus, o que houve?", "libera argos", "o Zeus libera argos quando?", "", None):
        assert zeus_libera.ouvir(texto, agora=1.0) is None
    assert zeus_libera.liberado("hestia", agora=1.0) is False
