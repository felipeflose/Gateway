from pathlib import Path

P = (Path(__file__).parents[1] / "gateway" / "panel.html").read_text(encoding="utf-8")


def test_a_aba_do_jano_nao_se_redesenha_sozinha():
    """A viagem recomeçava do zero a cada 8 s."""
    antes_do_timer = P[P.index("function go(k){"):].split("timer=setInterval", 1)[0]
    assert 'k==="jano")return;' in antes_do_timer
