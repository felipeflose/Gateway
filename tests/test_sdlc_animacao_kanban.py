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


def test_kanban():
    d = _node('const a={etapa:"coder",volta:2,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};const dd={execucoes:[{key:"KAN-7",status:"aplicado"}],ultima_rodada:{demandas:[{key:"KAN-8",situacao:"na fila"}]}};'
              'console.log(JSON.stringify(E.desenhar("kanban",a,true,dd)))')
    assert "KAN-8" in d["fundo"] and "✓ KAN-7" in d["fundo"] and d["mover"] == "translate(196px,38px)"
    assert "KAN-1 · 7b" in d["trem"]
