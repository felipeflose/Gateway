from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()


def test_tabela_modelo_por_estilo():
    assert "Modelo × estilo da spec" in T and "m.modelo_estilo" in T
    assert "primeira_volta_pct" in T and "ok_pct" in T


def test_perfis_na_tela():
    assert "Perfil de cada modelo" in T and "d.perfis" in T and ".avisos" in T and ".prova" in T
