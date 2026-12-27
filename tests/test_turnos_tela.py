"""A tela de turnos (Felipe, 24/12/2026)."""
import shutil
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "gateway/static/turnos_painel.js"


def test_o_que_a_tela_mostra():
    s = JS.read_text()
    for t in ("window.VIEW_TURNOS", "/v1/turnos", "/v1/talos", "de_dia", "virada", "cards_por_janela", "leva",
              "temperatura_c", "quente_24h_pct", "Investigador"):
        assert t in s, t


def test_javascript_valido():
    node = shutil.which("node") or "/opt/homebrew/bin/node"
    assert subprocess.run([node, "--check", str(JS)]).returncode == 0
