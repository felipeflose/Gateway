import pytest

from gateway import sdlc_parte
from gateway.sdlc_laco import _blocos

M = "=" * 3


def test_blocos_aceita_marca_torta():
    r = f"{M} EDITAR p.html {M}\n<<<<\n<b>x</b>\n>>> \n<b>y</b>\n{M} fim {M}\n"
    assert _blocos(r, {"p.html": "a\n<b>x</b>\n"})["p.html"] == "a\n<b>y</b>\n"


def test_resposta_sem_bloco_vira_erro_explicado(tmp_path):
    (tmp_path / "t.py").write_text("def test_x():\n    assert False\n")
    r = sdlc_parte.rodar("cab\n## Parte 1 — x\nfaça\n", 1, tmp_path, ["m"], 1, ["t.py"], ["a.py"],
                         pedir=lambda m, p, t: "não sei")
    assert not r["ok"] and "nenhum bloco reconhecido" in r["erro"]
