"""Dados da constelação do Ω e a marca de métrica nova."""
from pathlib import Path

from gateway import omega_ceu


def _omega(*codigos):
    mets = [{"codigo": c, "dimensao": "D1", "nome": "n " + c, "valor": "1", "meta": "<= 1", "ok": True, "pontos": 1.0,
             "peso_global_pct": 0.5, "ganho_max_omega_pct": 0.0, "o_que_e": "o", "por_que_importa": "p", "como_subir": "c"}
            for c in codigos]
    return {"omega_pct": 80.0, "calculado_em": 5.0,
            "pilares": [{"id": "p", "nome": "Pilar", "ordem": 1, "cor": "#fff", "extra": 1}],
            "ranking": [{"id": "zeus", "nome": "Zeus", "pilar": "p", "nota_pct": 90.0, "peso_exato_pct": 100.0,
                         "dimensoes": [{"id": "D1", "nome": "Dimensão um"}], "metricas": mets, "extra": 1}]}


def _novas(dados):
    return [m["codigo"] for r in dados["ranking"] for m in r["metricas"] if m["nova"]]


def test_formato():
    d, _ = omega_ceu.montar(_omega("A-1"), {})
    assert d["omega_pct"] == 80.0 and d["calculado_em"] == 5.0
    assert d["pilares"] == [{"id": "p", "nome": "Pilar", "ordem": 1, "cor": "#fff"}]
    r = d["ranking"][0]
    assert set(r) == {"id", "nome", "pilar", "nota_pct", "peso_exato_pct", "metricas"}
    assert r["metricas"][0] == {"codigo": "A-1", "nome": "n A-1", "valor": "1", "meta": "<= 1", "ok": True,
                                "pontos": 1.0, "peso": 0.5, "ganho": 0.0, "dim": "Dimensão um", "oque": "o",
                                "porque": "p", "como": "c", "nova": False}


def test_primeira_vez_marca_as_do_omega_vivo():
    d, vistas = omega_ceu.montar(_omega("A-1", "A-V-x"), {})
    assert _novas(d) == ["A-V-x"]
    assert vistas == {"codigos": ["A-1", "A-V-x"], "novas": ["A-V-x"]}


def test_fica_nova_ate_chegarem_outras():
    _, v = omega_ceu.montar(_omega("A-1", "A-V-x"), {})
    d, v = omega_ceu.montar(_omega("A-1", "A-V-x"), v)
    assert _novas(d) == ["A-V-x"]
    d, v = omega_ceu.montar(_omega("A-1", "A-V-x", "A-2"), v)
    assert _novas(d) == ["A-2"] and v["novas"] == ["A-2"]


def test_metrica_que_some_e_volta_nao_e_nova():
    _, v = omega_ceu.montar(_omega("A-1", "A-2"), {})
    _, v = omega_ceu.montar(_omega("A-1"), v)
    d, v = omega_ceu.montar(_omega("A-1", "A-2"), v)
    assert _novas(d) == [] and v["codigos"] == ["A-1", "A-2"]


def test_funcao_pura():
    fonte = Path(omega_ceu.__file__).read_text(encoding="utf-8")
    assert "import db" not in fonte and "while " not in fonte
