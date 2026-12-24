from pathlib import Path

R = Path(__file__).parents[1]


def test_pacote_do_rio_montado():
    js = (R / "gateway" / "static" / "rio.js").read_text(encoding="utf-8")
    assert js.startswith("var RioJano") or "RioJano=" in js


def test_fonte_tem_os_bracos_do_rio():
    tsx = (R / "painel-anim" / "src" / "rio" / "Rio.tsx").read_text(encoding="utf-8")
    for braco in ("nascente", "tronco", "qa", "prod", "recusadas"):
        assert f'b("{braco}"' in tsx
