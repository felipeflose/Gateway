"""Prova de código por qualidade: o corretor com respostas escritas à mão (sem modelo), a sandbox e o 'melhor'."""
import json
import time
from pathlib import Path

from tests.conftest import pais
from gateway import db, model_cards, provas_codigo as pc

BOAS = {
    "extrair_tokens": "```python\nimport re\ndef extrair_tokens(linha):\n    m = re.search(r'~([\\d,]+)\\s*tokens', linha)\n"
                      "    return int(m.group(1).replace(',', '')) if m else None\n```",
    "cto_total": "```python\nimport re, json\nt = open('saida.txt', encoding='utf-8').read()\n"
                 "tot = int(re.search(r'Total[^~]*~([\\d,]+)', t).group(1).replace(',', ''))\n"
                 "cm = int(re.search(r'CLAUDE\\.md\\s+~([\\d,]+)', t).group(1).replace(',', ''))\n"
                 "print(json.dumps({'total': tot, 'claude_md': cm}))\n```",
    "pytest_resumo": "```python\nimport re, json\nt = open('saida.txt').read()\n"
                     "g = lambda k: int(re.search(r'(\\d+) ' + k, t).group(1))\n"
                     "print(json.dumps({'passed': g('passed'), 'failed': g('failed'), 'skipped': g('skipped')}))\n```",
    "ferramenta_measure": "```python\nimport subprocess, sys, re, json\n"
                          "o = subprocess.run([sys.executable, 'ferramenta.py', 'measure', 'texto.md'], capture_output=True, text=True).stdout\n"
                          "t = int(re.search(r'~([\\d,]+) tokens', o).group(1).replace(',', ''))\n"
                          "w = int(re.search(r'\\((\\d+) palavras', o).group(1))\n"
                          "print(json.dumps({'tokens': t, 'palavras': w}))\n```",
    "criar_doc": "```python\nimport os, json\nos.makedirs('entrada', exist_ok=True)\n"
                 "partes = [f'## Parte {i}\\n' + ' '.join(f'palavra{j}' for j in range(200)) for i in range(6)]\n"
                 "open('entrada/doc.md', 'w').write('\\n\\n'.join(partes))\n"
                 "print(json.dumps({'palavras': len(open('entrada/doc.md').read().split())}))\n```",
    "indexerror": "```python\nimport json\ndados = {'itens': [3, 5, 8]}\nprint(json.dumps({'total': sum(dados['itens'])}))\n```",
    "plano_reducao": '{"medida": "reducao_pct", "criterio": {"op": ">=", "valor": 50}, "como": "mede antes e depois"}',
}
RUINS = {
    "extrair_tokens": "```python\ndef extrair_tokens(linha):\n    return int(linha.split('~')[1].split()[0])\n```",  # vírgula quebra
    "cto_total": "```python\nimport json\nprint(json.dumps({'total': 336, 'claude_md': 336}))\n```",
    "criar_doc": "```python\nimport json\nopen('doc.md','w').write('a ' * 1114)\nprint(json.dumps({'palavras': 1114}))\n```",
    "plano_reducao": '{"medida": "número de tokens antes e depois", "criterio": {"op": "==", "valor": 516}}',
}


def _t(i):
    return next(t for t in pc.TAREFAS if t["id"] == i)


def test_respostas_boas_passam_em_todas_as_qualidades():
    for i, resp in BOAS.items():
        r = pc.corrigir_tarefa(_t(i), resp)
        assert r["ok"], (i, r)
    assert {t["qualidade"] for t in pc.TAREFAS} == set(pc.QUALIDADES)


def test_respostas_ruins_reprovam():
    for i, resp in RUINS.items():
        assert not pc.corrigir_tarefa(_t(i), resp)["ok"], i


def test_sandbox_sem_rede_e_sem_pasta_do_usuario(tmp_path):
    codigo = ("import urllib.request, os\n"
              "try:\n    urllib.request.urlopen('https://example.com', timeout=5); print('REDE')\n"
              "except Exception: print('SEM_REDE')\n"
              f"try:\n    os.listdir({str(Path.home() / 'Documents')!r}); print('HOME')\n"
              "except Exception: print('SEM_HOME')\n")
    pasta = Path("/private/tmp") / f"gw_teste_{int(time.time() * 1000)}"
    pasta.mkdir()
    try:
        out = pc.rodar_na_sandbox(codigo, pasta)["saida"]
    finally:
        import shutil
        shutil.rmtree(pasta, ignore_errors=True)
    assert "SEM_REDE" in out and "SEM_HOME" in out


def test_melhor_por_qualidade(monkeypatch):
    from gateway import ai_queue
    monkeypatch.setattr(ai_queue, "get_queue", lambda: None)
    monkeypatch.setattr(model_cards, "_installed", lambda q: {"a:7b": {}, "b:14b": {}})
    monkeypatch.setattr(model_cards, "list_cards", lambda aptidao=None, **k: [
        {"model": "a:7b", "tipo": "codigo", "ram_gb_loaded": 4.3}, {"model": "b:14b", "tipo": "texto", "ram_gb_loaded": 8.7}])
    for model, notas, seg in [("a:7b", {"ler_saida": 0.5, "preparar": 1.0}, 80), ("b:14b", {"ler_saida": 1.0, "preparar": 1.0}, 200)]:
        res = {"model": model, "versao": pc.VERSAO, "notas": notas, "segundos": seg, "tarefas": []}
        pais(modelos=[model])
        db.execute("INSERT INTO provas_codigo(model, resultado, versao, medido_em) VALUES(?,?,?,?)",
                   (model, json.dumps(res), pc.VERSAO, time.time()))
    assert pc.melhor("ler_saida")["model"] == "b:14b"
    assert pc.melhor("preparar")["model"] == "a:7b"          # empate na nota: o mais rápido
    assert pc.melhor("ler_saida", max_ram_gb=6)["model"] == "a:7b"
    assert pc.melhor("corrigir") is None


def test_esteira_corretor_conserta_com_o_erro_real(monkeypatch):
    """O escritor erra (o mesmo erro real de 02/12: split(': ')); o corretor recebe a saída e conserta."""
    ruim = ("```python\nimport json\nfor l in open('saida.txt'):\n    if 'CLAUDE.md' in l:\n"
            "        c = int(l.split(': ')[1])\nprint(json.dumps({'total': 0, 'claude_md': c}))\n```")
    vistos = []

    def falso(q, model, prompt, json_mode):
        vistos.append((model, prompt))
        if model == "escritor":
            return ruim, 1.0
        assert "Error" in prompt and "split(': ')" in prompt   # o corretor vê o código e o erro real (o de cada tarefa)
        return BOAS.get(next(t for t in pc.TAREFAS if t["prompt"] in prompt)["id"], ruim), 1.0
    monkeypatch.setattr(pc, "_perguntar", falso)
    r = pc.medir_esteira("escritor", "corretor", q=object())
    assert r["acertos"] == 4 and all(t["correcoes"] == 1 for t in r["tarefas"])
    assert pc.melhor_esteira()["combo"] == "escritor + corretor"
