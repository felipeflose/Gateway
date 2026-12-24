"""A arma leve do Prometeu fica no SSD mesmo sem 100% nas provas."""
from gateway import disco, prometeu_leve, zeus


def test_a_arma_leve_fica_e_os_outros_seguem_a_regra(monkeypatch):
    monkeypatch.setattr(disco, "nota_cheia", lambda m: False)
    monkeypatch.setattr(disco, "fazendo_prova", lambda: set())
    monkeypatch.setattr(zeus, "segura_no_ssd", lambda m: False)
    monkeypatch.setattr(prometeu_leve, "atual", lambda: "bom:1.7b")
    assert disco.motivo_para_ficar("bom:1.7b") == "arma leve do Prometeu"
    assert disco.motivo_para_ficar("outro:14b") is None
