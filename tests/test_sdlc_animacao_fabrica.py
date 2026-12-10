import json, shutil, subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_fabrica():
    d = _node('const a={etapa:"coder",volta:2,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};console.log(JSON.stringify(E.desenhar("fabrica",a,true)))')
    assert "est-correia on" in d["fundo"] and "est-robo on" in d["fundo"] and "📦" in d["trem"]
    assert d["mover"] == "translate(252px,77px)" and "qwen2.5-coder:7b" in d["fundo"]
