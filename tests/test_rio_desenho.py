from pathlib import Path

R = Path(__file__).parents[1]


def test_pacote_do_rio_montado():
    js = (R / "gateway" / "static" / "rio.js").read_text(encoding="utf-8")
    assert js.startswith("var RioJano") or "RioJano=" in js


def test_viagem_tem_os_portos():
    tsx = (R / "painel-anim" / "src" / "rio" / "Rio.tsx").read_text(encoding="utf-8")
    for porto in ("Troia", "Lotófagos", "Ogígia", "Eana", "Cila e Caríbdis", "Ítaca"):
        assert porto in tsx
