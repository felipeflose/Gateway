"""O 2º gráfico do Talos desenha chamadas de LLM e erros."""
import json
import shutil
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "gateway/static/talos_painel.js"

RODAR = """
global.window = {};
global.esc = (s) => String(s);
const d = JSON.parse(process.argv[2]);
global.api = async (u) => (u === "/v1/talos" ? d : null);
require(process.argv[1]);
const v = {};
window.VIEW_TALOS(v).then(() => process.stdout.write(v.innerHTML));
"""


def desenhar(extra):
    t = 1_800_000_000
    leitura = lambda i: {"ts": t - 7200 + i * 3600, "swap_gb": 1, "livre_gb": 5, "temp_c": 60}
    d = {"metricas": [], "memoria": {"nivel": 1, "nome": "normal", "livre_gb": 5, "swap_gb": 1}, "modo_calor": {},
         "leituras": [leitura(0), leitura(1), leitura(2)], "limite_swap_gb": 6, "programas_gb": {}, "decisoes": [],
         "paradas": [], "analise": None, "por_modelo": [],
         "cards_24h": [{"ts": t - 3600, "hora": t - 3600, "local": 1, "agy": 2}], **extra}
    node = shutil.which("node") or "/opt/homebrew/bin/node"
    r = subprocess.run([node, "-e", RODAR, str(JS), json.dumps(d)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_desenha_chamadas_e_erros_no_segundo_grafico():
    t = 1_800_000_000
    h = desenhar({"llm_24h": [{"ts": t - 3600, "hora": t - 3600, "llm": 137, "erros": 9},
                              {"ts": t, "hora": t, "llm": 3, "erros": 0}]})
    assert "Chamadas LLM (140)" in h and "Erros (9)" in h
    segundo = h.split('aria-label="Temperatura do chip')[1].split("</svg>")[0]
    assert "137 chamada(s) de LLM" in segundo and "9 erro(s)" in segundo
    assert segundo.count("<polyline") == 5
    assert "1 card(s)" in segundo and "2 card(s)" in segundo


def test_sem_a_serie_o_grafico_continua():
    h = desenhar({})
    assert "Cards agy (2)" in h and "Chamadas LLM (0)" in h
