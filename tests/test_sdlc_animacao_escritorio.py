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


def test_escritorio():
    d = _node('const a={etapa:"coder",volta:2,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};const dd={passos:[{etapa:"coder",modelo:"deepseek-coder:1.3b"}]};'
              'console.log(JSON.stringify({e:E.desenhar("escritorio",a,true,dd),m:[E.mesa(null),'
              'E.mesa({etapa:"coder",modelo:"qwen2.5-coder:1.5b"}),E.mesa(a),E.mesa({etapa:"tech_lead"})]}))')
    assert d["m"] == [0, 1, 2, 3]
    assert "deepseek-coder:1.3b" in d["e"]["fundo"] and "est-robo on" in d["e"]["fundo"] and "est-balao" in d["e"]["fundo"]
    assert "KAN-1" in d["e"]["trem"] and d["e"]["mover"] == "translate(405px,109px)"
