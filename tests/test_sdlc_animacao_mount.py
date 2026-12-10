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


def test_mount_e_css():
    t = JS.read_text()
    assert 'window.EsteiraAoVivo = { mount, desenhar, posicao, mesa, ETAPAS, ESTILOS };' in t
    assert 'opts.api("/v1/admin/sdlc")' in t and "dados.agora" in t and "dados.passos" in t
    assert "@keyframes estPulso" in t and "@keyframes estBalao" in t and "setInterval" in t
    assert _node('console.log(JSON.stringify(typeof E.mount))') == "function"
