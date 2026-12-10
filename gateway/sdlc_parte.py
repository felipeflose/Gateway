import re, subprocess, json, urllib.request
from pathlib import Path
from . import config
from .sdlc_laco import _blocos
from .sdlc import escrever
import sys
import argparse
import difflib

TEMPS = [0.2, 0.6, 0.9, 1.0]

def montar(spec_txt, n, worktree, arquivos, grandes, tentativa, erro) -> str:
    decisoes = spec_txt.split("## Parte 1")[0]
    parte = re.search(rf"## Parte {n} .*?(?=\n---\n|\Z)", spec_txt, flags=re.S).group(0)
    txt = decisoes + "\n" + parte + "\n"
    for a in arquivos:
        if a in grandes:
            txt += f"--- {a}: arquivo grande, use só EDITAR ---\n"
            continue
        p = Path(worktree) / a
        txt += f"--- {a} (versão atual) ---\n" + (p.read_text() if p.exists() else "(arquivo novo)\n") + "--- fim ---\n"
    if erro:
        txt += "SUA TENTATIVA ANTERIOR:\n" + tentativa + "\nERRO:\n" + erro[-1200:] + "\n"
    FORMATO = """
    RESPONDA SÓ COM OS ARQUIVOS, sem explicação. Para cada arquivo, escreva:
    === caminho/do/arquivo.py ===
    (o arquivo inteiro)
    === fim ===
    Para arquivo grande, mude só um trecho:
    === EDITAR caminho/do/arquivo.py ===
    <<<<
    (trecho exato que existe hoje)
    ====
    (trecho novo)
    >>>>
    === fim ===
    Arquivos que você pode escrever: {arquivos}
    """
    return txt + FORMATO.format(arquivos=", ".join(arquivos))

def pedir(modelo, prompt, temperatura) -> str:
    url = "http://127.0.0.1:3050/v1/ai/generate"
    headers = {"Authorization": f"Bearer {config.env('ADMIN_TOKEN')}", "Content-Type": "application/json"}
    data = {
        "model": modelo,
        "prompt": prompt,
        "category": "sdlc",
        "priority": 5,
        "wait": True,
        "options": {
            "temperature": temperatura,
            "num_ctx": 8192,
            "num_predict": 2500
        }
    }
    try:
        req = urllib.request.Request(url, headers=headers, data=json.dumps(data).encode())
        with urllib.request.urlopen(req, timeout=1800) as response:
            return json.load(response)["response"]
    except Exception as e:
        return f"(a fila falhou: {e})"

def rodar(spec_txt, n, worktree, modelos, voltas, testes, arquivos, grandes=(), pedir=pedir) -> dict:
    worktree = Path(worktree)
    originais = {a: (worktree / a).read_text() if (worktree / a).exists() else None for a in arquivos}
    for modelo in modelos:
        erro, tentativa = "", ""
        for volta in range(1, voltas + 1):
            for a, txt in originais.items():
                if txt is None: (worktree / a).unlink(missing_ok=True)
                else: (worktree / a).write_text(txt)
            atuais = {a: txt or "" for a, txt in originais.items()}
            prompt = montar(spec_txt, n, worktree, arquivos, grandes, tentativa, erro)
            resposta = pedir(modelo, prompt, TEMPS[min(volta, len(TEMPS)) - 1])
            tentativa = resposta[-3000:]
            try:
                escrever(worktree, list(arquivos), _blocos(resposta, atuais))
            except Exception as e:
                erro = str(e); continue
            encolheu = [a for a in grandes if originais.get(a) and len((worktree / a).read_text()) < 0.8 * len(originais[a])]
            if encolheu:
                erro = "arquivo grande reescrito pela metade: " + ", ".join(encolheu) + ". Use só EDITAR com o trecho exato."
                continue
            try:
                t = subprocess.run([sys.executable, "-m", "pytest", "-q", *testes], cwd=worktree,
                                   capture_output=True, text=True, timeout=180)
                ok, erro = t.returncode == 0, (t.stdout + t.stderr)
            except subprocess.TimeoutExpired:
                ok, erro = False, "travou: passou de 180 s"
            if ok:
                return {"ok": True, "modelo": modelo, "volta": volta,
                        "auditoria": auditar(spec_txt, n, worktree, originais, pedir)}
    for a, txt in originais.items():
        if txt is None: (worktree / a).unlink(missing_ok=True)
        else: (worktree / a).write_text(txt)
    return {"ok": False, "modelo": modelos[-1], "volta": voltas, "erro": erro[-1200:]}

AUDITOR = "phi4:14b"


def auditar(spec_txt, n, worktree, originais, pedir=pedir) -> str:
    parte = re.search(rf"^## Parte {n} .*?(?=\n---\n|\Z)", spec_txt, flags=re.S | re.M).group(0).split("### Teste")[0]
    d = ""
    for a, antes in originais.items():
        depois = (Path(worktree) / a).read_text()
        d += "".join(difflib.unified_diff((antes or "").splitlines(True), depois.splitlines(True), a, a))
    prompt = (f"Você audita a entrega de um modelo local. Parte da spec:\n{parte}\n\nDiff entregue:\n{d[-9000:]}\n\n"
              "A parte da spec acima É o pedido: o que ela manda mudar não é erro. "
              "Os testes da parte já passaram. Responda em pt-BR, até 8 linhas, sem repetir o diff:\n"
              "1. O que o código fez diferente da spec, ou a mais do que ela pede.\n"
              "2. O que a spec deixou ambíguo ou faltando, e que fez ou poderia fazer o modelo errar.\n"
              "Se estiver tudo certo, responda só: OK")
    try:
        return pedir(AUDITOR, prompt, 0.2).strip()
    except Exception as e:
        return f"auditoria falhou: {e}"


def principal(argv, rodar=rodar):
    ap = argparse.ArgumentParser()
    ap.add_argument("spec"); ap.add_argument("n", type=int); ap.add_argument("worktree")
    for nome in ("--modelos", "--testes", "--arquivos"):
        ap.add_argument(nome, nargs="+", required=True)
    ap.add_argument("--grandes", nargs="+", default=[])
    ap.add_argument("--voltas", type=int, default=2)
    a = ap.parse_args(argv)
    r = rodar(Path(a.spec).read_text(), a.n, Path(a.worktree), a.modelos, a.voltas, a.testes, a.arquivos, a.grandes)
    print(json.dumps(r))
    return r

if __name__ == "__main__":
    principal(sys.argv[1:])
