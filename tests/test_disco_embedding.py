"""Felipe, 24/12/2026: embedding não faz as provas do Prometeu, então a regra do 100% não vale para ele."""
from gateway import disco


def test_embedding_fica(monkeypatch):
    monkeypatch.setattr(disco, "guardar_modelos", lambda: False)
    assert disco.motivo_para_ficar("nomic-embed-text:latest") == "embedding não faz prova"
    assert disco.pode_apagar_depois_de_usar("outro-embed:1b") is False


def test_modelo_de_texto_continua_saindo():
    assert disco.motivo_para_ficar("phi4:14b") is None
