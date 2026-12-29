import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("omega_foto", Path(__file__).parent.parent / "scripts" / "omega_foto.py")
foto = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(foto)


def _omega(pct, **pontos):
    return {"omega_pct": pct, "calculado_em": 1.0, "ranking": [{"metricas": [
        {"codigo": c, "nome": c, "valor": p, "pontos": p} for c, p in pontos.items()]}]}


def test_compara_diz_o_que_virou_verde_e_o_que_regrediu():
    antes = foto.resumir(_omega(87.0, A=0.0, B=1.0, C=1.0))
    depois = foto.resumir(_omega(88.0, A=1.0, B=0.5, C=1.0, D=0.0))
    d = foto.comparar(antes, depois)
    assert d == {"omega": (87.0, 88.0), "viraram_verdes": ["A"], "regrediram": ["B"], "novas_falhando": ["D"]}
