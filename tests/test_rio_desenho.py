from pathlib import Path

R = Path(__file__).parents[1]


def test_pacote_do_rio_montado():
    js = (R / "gateway" / "static" / "rio.js").read_text(encoding="utf-8")
    assert js.startswith("var RioJano") or "RioJano=" in js


def test_fonte_e_um_rio_sem_ilhas():
    tsx = (R / "painel-anim" / "src" / "rio" / "Rio.tsx").read_text(encoding="utf-8")
    assert "const largura" in tsx and "<ellipse" not in tsx
