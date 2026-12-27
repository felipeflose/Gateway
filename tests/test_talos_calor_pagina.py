"""A aba do Talos mostra o KPI "Mac frio" (Felipe, 24/12/2026)."""
import re
import shutil
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "gateway/static/talos_painel.js"


def test_cartao_mac_frio():
    s = JS.read_text()
    assert "Mac frio" in s
    for i in ("quente_24h_pct", "temp_media_24h_c", "ia_ritmo_pct"):
        assert i in s
    assert s.index("Mac frio") > s.index("window.VIEW_TALOS")


def test_o_que_ja_existia_fica():
    s = JS.read_text()
    for t in ("Últimas 24 horas", "O que o Claude achou", "Medidas e metas", "Quem ocupa a memória", "Paradas em 7 dias"):
        assert t in s


def test_javascript_valido():
    node = shutil.which("node") or "/opt/homebrew/bin/node"
    assert subprocess.run([node, "--check", str(JS)]).returncode == 0
