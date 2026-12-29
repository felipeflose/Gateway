import subprocess

from gateway import jano

from .test_jano_entregar import mundo  # noqa: F401


def test_queda_leva_o_motivo_ao_caronte(mundo, monkeypatch):  # noqa: F811
    voltas, ao_caronte = [set()], []

    def testes(*a, **k):
        if voltas:
            return voltas.pop()
        raise subprocess.TimeoutExpired("pytest", 1500)

    monkeypatch.setattr(jano, "testes", testes)
    monkeypatch.setattr(jano, "_ao_caronte", lambda ramo, r: ao_caronte.append((ramo, r["motivo"])))
    r = jano.entregar("card")
    assert r["status"] == "reprovado_qa" and "TimeoutExpired" in r["motivo"]
    assert ao_caronte == [("card", r["motivo"])]
