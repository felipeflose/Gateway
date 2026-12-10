from gateway.sdlc_laco import _blocos

M = "=" * 3


def test_blocos_acha_trecho_sem_espaco_e_conserta_setas():
    r = f"{M} EDITAR p.html {M}\n<<<<\n<b>x</b>\n>>>>\n<b>y</b>\n{M} fim {M}\n"
    assert _blocos(r, {"p.html": "a\n <b>x</b>\nc\n"})["p.html"] == "a\n<b>y</b>\nc\n"
