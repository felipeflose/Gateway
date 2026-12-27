import json
import subprocess
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "gateway" / "static" / "processo_painel.js"
BASE = """
const caixas = {processos: {innerHTML: ""}, "processo-detalhe": {innerHTML: ""}};
global.window = global;
global.document = {getElementById: (i) => caixas[i] || null};
global.esc = (t) => String(t ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;");
const pedidos = [];
"""


def node(corpo):
    codigo = BASE + JS.read_text(encoding="utf-8") + "\n(async () => {" + corpo + "})().catch((e) => {console.error(e); process.exit(1)});"
    r = subprocess.run(["node", "-e", codigo], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_tabela_do_pior_para_o_melhor_e_sem_nota_no_fim():
    h = node("""const d = (nota) => ({nota, verde: 1, vermelho: 2, cinza: 97});
      console.log(JSON.stringify(processosTabela({agentes: {bom: d(90), vazio: d(null), ruim: d(10)}})))""")
    assert h.index(">ruim<") < h.index(">bom<") < h.index(">vazio<")
    assert "10%" in h and "sem dado" in h and "null" not in h
    assert "abrirProcesso('ruim')" in h and 'id="processo-detalhe"' in h


def test_sem_medicao():
    assert "Ainda sem medição" in node("console.log(JSON.stringify(processosTabela({agentes: {}})))")


def test_detalhe_vermelho_primeiro_meta_e_escape():
    h = node("""const m = (nome, valor, cor, minimo, maximo) => ({processo: "<b>P", nome, valor, unidade: "%", cor, minimo, maximo});
      console.log(JSON.stringify(processoDetalhe({agente: "cerbero", metricas: [
        m("cinza1", null, "cinza", null, 5), m("verde1", 95, "verde", 90, null), m("verm1", 0, "vermelho", 0.3, 3)]})))""")
    assert h.index("verm1") < h.index("verde1") < h.index("cinza1")
    assert "&lt;b>P" in h and "<b>P" not in h
    assert "mínimo 0.3, até 3" in h and "mínimo 90<" in h and "0 %" in h and "null" not in h


def test_montar_e_abrir_buscam_na_rota():
    r = node("""global.api = async (u) => {pedidos.push(u); return u === "/v1/processos"
        ? {agentes: {"mac-mini": {nota: 5, verde: 1, vermelho: 19, cinza: 80}}} : {agente: "mac-mini", metricas: []}};
      await montarProcessos(); await abrirProcesso("mac-mini");
      console.log(JSON.stringify([pedidos, caixas.processos.innerHTML, caixas["processo-detalhe"].innerHTML]))""")
    assert r[0] == ["/v1/processos", "/v1/processos/mac-mini"] and "mac-mini" in r[1] and "mac-mini" in r[2]


def test_rota_fora_do_ar_nao_quebra_a_aba():
    h = node("""global.api = async () => {throw new Error("fora")};
      await montarProcessos(); console.log(JSON.stringify(caixas.processos.innerHTML))""")
    assert "Ainda sem medição" in h
