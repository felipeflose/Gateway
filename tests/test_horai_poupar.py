from datetime import datetime

from gateway import horai


def test_prova_de_modelo_so_fora_do_dia(monkeypatch):
    monkeypatch.setattr(horai, "PROVAS_SO_FORA_DO_DIA", True)
    t = lambda *a: datetime(*a).timestamp()
    assert horai.poupar(t(2026, 12, 29, 10, 0))
    assert not horai.poupar(t(2026, 12, 29, 20, 0))
    assert not horai.poupar(t(2026, 1, 3, 10, 0))     # sábado
