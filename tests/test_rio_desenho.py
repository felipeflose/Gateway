import json
import shutil
import subprocess
from pathlib import Path

JS = Path(__file__).parents[1] / "gateway" / "static" / "rio.js"
NODE = shutil.which("node") or "/opt/homebrew/bin/node"
D = {"epicos": 377, "cards": 2924, "a_fazer": 2119, "dev": 282, "feitos": 523, "qa": 56, "prod": 40, "recusadas": 16}


def _svg(d):
    cod = "const r=require(process.argv[1]);process.stdout.write(r(JSON.parse(process.argv[2])))"
    return subprocess.run([NODE, "-e", cod, str(JS), json.dumps(d)], capture_output=True, text=True, check=True).stdout


def test_desenha_os_bracos_com_numeros():
    s = _svg(D)
    assert s.startswith("<svg") and s.endswith("</svg>") and s.count("<path") == 6
    for t in ("Épicos 377", "Cards 2924", "A fazer 2119", "Em dev 282", "QA 56 entregas", "Prod 40 entregas", "Recusadas 16"):
        assert t in s, t


def test_largura_proporcional():
    s = _svg(D)
    for larg in (120, 87, 33, 12, 21, 15):
        assert f'stroke-width="{larg}"' in s, larg


def test_sem_dado_nao_quebra():
    s = _svg({k: 0 for k in D})
    assert "NaN" not in s and "Cards 0" in s
