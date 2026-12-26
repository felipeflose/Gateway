"""A constelação do Ω está ligada ao painel."""
import shutil
import subprocess
from pathlib import Path

import pytest

GW = Path(__file__).resolve().parents[1] / "gateway"


def test_painel_carrega_e_abre_a_constelacao():
    assert "/static/constelacao_painel.js" in (GW / "panel.html").read_text(encoding="utf-8")
    assert 'onclick="omConstelacao()"' in (GW / "static/omega_painel.js").read_text(encoding="utf-8")
    assert 'onclick="omConstelacao()"' in (GW / "static/olimpo/omega_cena.js").read_text(encoding="utf-8")
    assert "window.omConstelacao" in (GW / "static/constelacao_painel.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="sem node")
def test_javascript_valido():
    subprocess.run(["node", "--check", str(GW / "static/constelacao_painel.js")], check=True)
    subprocess.run(["node", "--check", str(GW / "static/olimpo/omega_cena.js")], check=True)
