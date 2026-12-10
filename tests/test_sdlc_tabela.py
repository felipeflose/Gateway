from gateway import sdlc_tabela


def test_modelo_estilo():
    partes = [
        {"parte": 1, "ok": False, "modelo": "a", "volta": 2, "segundos": 60, "estilo": "livre"},
        {"parte": 1, "ok": True, "modelo": "a", "volta": 1, "segundos": 120, "estilo": "livre"},
        {"parte": 2, "ok": True, "modelo": "a", "volta": 1, "segundos": 30, "estilo": "copiado"},
        {"parte": 3, "ok": True, "modelo": "b", "volta": 2, "segundos": 60},
    ]
    t = sdlc_tabela.modelo_estilo(partes)
    assert t["a · livre"] == {"rodadas": 2, "ok_pct": 50, "primeira_volta_pct": 50, "minutos": 3.0}
    assert t["a · copiado"] == {"rodadas": 1, "ok_pct": 100, "primeira_volta_pct": 100, "minutos": 0.5}
    assert t["b · ?"] == {"rodadas": 1, "ok_pct": 100, "primeira_volta_pct": 0, "minutos": 1.0}
    assert sdlc_tabela.modelo_estilo([]) == {}
