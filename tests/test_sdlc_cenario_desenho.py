import json, shutil, subprocess
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "gateway/static/esteira.js"
NODE = shutil.which("node")


def _node(codigo):
    prog = "global.window={};require(%s);const E=window.EsteiraAoVivo;%s" % (json.dumps(str(JS)), codigo)
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


A = 'const a={etapa:"coder",volta:1,alvo:"KAN-1",modelo:"qwen2.5-coder:7b"};'
D = ('const d=(nota,v1,cm,fm,fc)=>({passos:[],metricas:{falhas_modelo:fm,falhas_claude:fc,nota:{valor:nota,itens:['
     '{nome:"primeira_volta",valor:v1},{nome:"codigo_do_modelo",valor:cm}]}}});')


def test_ceu_em_todos_os_estilos():
    r = _node(A + D + 'console.log(JSON.stringify(E.ESTILOS.map(s=>E.desenhar(s[0],a,true,d(9,100,100,0,0)))))')
    for x in r:
        assert "est-clima" in x["fundo"] and "☀️" in x["fundo"]
    r = _node(A + 'console.log(JSON.stringify(E.desenhar("metro",a,true,{passos:[]})))')
    assert "🌫️" in r["fundo"]


def test_metro_velocidade_e_a_primeira_volta():
    r = _node(A + D + 'console.log(JSON.stringify([E.desenhar("metro",a,true,d(9,100,100,0,0)),'
              'E.desenhar("metro",a,true,d(3,0,0,0,0)),E.desenhar("metro",a,true,{passos:[]})]))')
    assert [x["duracao"] for x in r] == [1, 5, 3]


def test_escritorio_humor_e_salario():
    r = _node(A + D + 'console.log(JSON.stringify([E.desenhar("escritorio",a,true,d(9,100,100,0,0)),'
              'E.desenhar("escritorio",a,true,d(3,10,40,0,0))]))')
    assert r[0]["fundo"].count("est-humor") == 4 and "😄" in r[0]["fundo"] and r[0]["fundo"].count("💰") == 5
    assert "😟" in r[1]["fundo"] and r[1]["fundo"].count("💰") == 2


def test_fabrica_pilha_de_sucata():
    r = _node(A + D + 'console.log(JSON.stringify([E.desenhar("fabrica",a,true,d(5,50,50,2,1)),'
              'E.desenhar("fabrica",a,true,d(5,50,50,9,9)),E.desenhar("fabrica",a,true,d(9,100,100,0,0))]))')
    assert [x["fundo"].count("🗑️") for x in r] == [3, 5, 0]


def test_mount_aplica_a_velocidade():
    t = JS.read_text()
    assert "transitionDuration" in t and "r.duracao" in t
