import json, shutil, subprocess
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


R = 'const r={fundo:"F",trem:"T",mover:"M"};'
D = ('const d=(nota,v1,cm,fm,fc)=>({passos:[],metricas:{falhas_modelo:fm,falhas_claude:fc,nota:{valor:nota,itens:['
     '{nome:"primeira_volta",valor:v1},{nome:"codigo_do_modelo",valor:cm}]}}});')


def test_mantem_o_que_veio_e_poe_o_ceu():
    x = _node(R + D + 'console.log(JSON.stringify(E.cenario("metro",d(9,100,100,0,0),r)))')
    assert x["fundo"].startswith("F") and x["trem"] == "T" and x["mover"] == "M"
    assert "est-clima" in x["fundo"] and "☀️" in x["fundo"] and "céu limpo" in x["fundo"]
    assert "🌫️" in _node(R + 'console.log(JSON.stringify(E.cenario("mini",{passos:[]},r)))')["fundo"]
    assert "🌫️" in _node(R + 'console.log(JSON.stringify(E.cenario("mini",undefined,r)))')["fundo"]


def test_duracao():
    x = _node(R + D + 'console.log(JSON.stringify([E.cenario("metro",d(9,100,100,0,0),r),'
              'E.cenario("kanban",d(3,0,0,0,0),r),E.cenario("metro",{passos:[]},r)]))')
    assert [y["duracao"] for y in x] == [1, 5, 3]


def test_escritorio_e_fabrica():
    x = _node(R + D + 'console.log(JSON.stringify([E.cenario("escritorio",d(9,100,100,0,0),r),'
              'E.cenario("escritorio",d(3,10,40,0,0),r),E.cenario("fabrica",d(5,50,50,2,1),r),'
              'E.cenario("fabrica",d(5,50,50,9,9),r),E.cenario("metro",d(5,50,100,9,9),r)]))')
    assert x[0]["fundo"].count("est-humor") == 4 and x[0]["fundo"].count("😄") == 4 and x[0]["fundo"].count("💰") == 5
    assert x[1]["fundo"].count("😟") == 4 and x[1]["fundo"].count("💰") == 2
    assert [y["fundo"].count("🗑️") for y in x[2:4]] == [3, 5]
    assert "💰" not in x[4]["fundo"] and "🗑️" not in x[4]["fundo"] and "est-humor" not in x[4]["fundo"]
