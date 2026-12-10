import json, shutil, subprocess
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_clima_humor_ritmo():
    d = _node('console.log(JSON.stringify({c:[null,9,7,5,2].map(E.clima),h:[null,8,6,4,3.9].map(E.humor),'
              'r:[null,100,0,50].map(E.ritmo)}))')
    assert [c["icone"] for c in d["c"]] == ["🌫️", "☀️", "🌤️", "🌧️", "⛈️"]
    assert [c["cor"] for c in d["c"]] == ["var(--muted)", "var(--ok)", "var(--warn)", "var(--warn)", "var(--bad)"]
    assert d["c"][0]["frase"] == "sem dados ainda" and d["c"][4]["frase"] == "tempestade: olhe o pior KPI"
    assert d["h"] == ["😶", "😄", "🙂", "😐", "😟"]
    assert d["r"] == [3, 1, 5, 3]


def test_export_antigo_continua():
    t = JS.read_text()
    assert "window.EsteiraAoVivo = { mount, desenhar, posicao, mesa, ETAPAS, ESTILOS };" in t
