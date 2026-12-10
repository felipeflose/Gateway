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


def test_base_desenha_metro_e_mini():
    t = JS.read_text()
    assert 'desenhar, posicao, mesa, ETAPAS, ESTILOS };' in t and "import " not in t
    d = _node('const a={etapa:"coder",volta:2,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};console.log(JSON.stringify({m:E.desenhar("metro",a,true),n:E.desenhar("mini",a,true),'
              'p:[E.posicao(null),E.posicao({etapa:"falhou"}),E.posicao({etapa:"pronto"})],e:E.ESTILOS.length}))')
    assert d["p"] == [0, 2, 4] and d["e"] == 5
    assert "KAN-1" in d["m"]["trem"] and d["m"]["mover"] == "translate(210px,33px)" and 'stroke-dasharray="5 5"' in d["m"]["fundo"]
    assert "qwen2.5-coder:7b" in d["n"]["fundo"] and "est-pulso" in d["n"]["fundo"]
