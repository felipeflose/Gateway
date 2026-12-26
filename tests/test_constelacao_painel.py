"""A constelação do Ω está ligada ao painel."""
import shutil
import subprocess
from pathlib import Path

import pytest

GW = Path(__file__).resolve().parents[1] / "gateway"


def test_painel_carrega_e_abre_a_constelacao():
    painel = (GW / "panel.html").read_text(encoding="utf-8")
    constel = (GW / "static/constelacao_painel.js").read_text(encoding="utf-8")
    assert "/static/constelacao_painel.js" in painel
    assert '["constelacao","✨ Constelação"]' in painel
    assert "constelacao:v=>window.VIEW_CONSTELACAO(v)" in painel
    assert 'onclick="omConstelacao()"' in (GW / "static/omega_painel.js").read_text(encoding="utf-8")
    assert 'onclick="omConstelacao()"' in (GW / "static/olimpo/omega_cena.js").read_text(encoding="utf-8")
    assert "window.omConstelacao" in constel and "window.VIEW_CONSTELACAO" in constel
    assert "g.moveTo(0, 0); g.lineTo(s.x, s.y)" in constel and "g.moveTo(0, 0); g.lineTo(r.x, r.y)" in constel


def test_rota_http_constelacao_redireciona():
    from fastapi.testclient import TestClient
    from gateway.main import app

    r = TestClient(app).get("/constelacao", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/#constelacao"


@pytest.mark.skipif(not shutil.which("node"), reason="sem node")
def test_javascript_valido():
    subprocess.run(["node", "--check", str(GW / "static/constelacao_painel.js")], check=True)
    subprocess.run(["node", "--check", str(GW / "static/olimpo/omega_cena.js")], check=True)
    subprocess.run(["node", "--check", str(GW / "static/olimpo/olimpo_vivo.js")], check=True)
