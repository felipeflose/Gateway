"""O dossiê do Talos entrega a série de chamadas e erros."""
from gateway import macmem, talos

AGORA = 1_800_000_000.0


def test_dossie_tem_llm_24h(monkeypatch):
    monkeypatch.setattr(macmem, "estado", lambda max_age_s=0: {"nivel": 1, "nome": "normal", "total_gb": 16.0, "livre_gb": 5.0, "swap_gb": 1.0, "wired_gb": 2.0})
    d = talos.dossie(AGORA)
    assert len(d["llm_24h"]) == 24 and {"ts", "hora", "llm", "erros"} <= set(d["llm_24h"][0])
    assert len(d["cards_24h"]) == 24
