import re
import os
import shutil
import tempfile
import requests
from pathlib import Path
import subprocess
import time
from gateway import db, audit

RAIZ = Path.home() / ".sdlc"
class SdlcErro(Exception): pass

def cards_prontos(buscar=None):
    base = os.environ.get("GATEWAY_JIRA_URL", "https://feelipflose.atlassian.net")
    email = os.environ.get("GATEWAY_JIRA_EMAIL")
    token = os.environ.get("GATEWAY_JIRA_TOKEN")
    jql = 'labels = "pronto-para-ia" AND statusCategory = "To Do" ORDER BY created'
    issues = buscar(jql) if buscar else requests.get(base + "/rest/api/3/search/jql", params={"jql": jql, "fields": "labels,description"}, auth=(email, token), timeout=30).json()["issues"]
    cards = []
    for issue in issues:
        labels = issue["fields"]["labels"]
        app = next((label for label in labels if label != "sdlc" and label != "pronto-para-ia"), None)
        if not app:
            cards.append({"key": issue["key"], "erro": "falta app"})
            continue
        desc = adf_to_text(issue["fields"]["description"])
        spec = _campo(desc, "Spec")
        aceite = _campo(desc, "Aceite")
        arquivos = _campo(desc, "Arquivos")
        pedido = _campo(desc, "Pedido")
        if not spec or not aceite or not arquivos:
            cards.append({"key": issue["key"], "erro": f"falta {', '.join(filter(None, ['Spec', 'Aceite', 'Arquivos'] if not spec else ['Aceite', 'Arquivos'] if not aceite else ['Arquivos']))}"})
            continue
        nivel = (_campo(desc, "Nível") or "pleno").strip().lower().replace("ú", "u").replace("ê", "e")
        cards.append({"key": issue["key"], "app": app, "spec": spec, "aceite": aceite.strip("`"), "arquivos": [a.replace("(novo)", "").strip() for a in arquivos.split(",") if a.strip()], "pedido": pedido, "descricao": desc, "nivel": nivel})
    return cards

def _campo(descricao, nome):
    match = re.search(rf"^\s*(?:\*\*)?{nome}:(?:\*\*)?[ \t]*(.+)$", descricao, re.M)
    return match.group(1).strip() if match else None


def adf_to_text(adf):
    if adf is None:
        return ""
    elif isinstance(adf, str):
        return adf
    elif isinstance(adf, list):
        return "\n".join(adf_to_text(x) for x in adf)
    elif isinstance(adf, dict):
        tipo = adf.get("type")
        if tipo == "text":
            return adf.get("text", "")
        elif tipo == "hardBreak":
            return "\n"
        filhos = adf.get("content") or []
        if tipo in ("paragraph", "heading", "codeBlock"):
            return "".join(adf_to_text(x) for x in filhos)
        else:
            return "\n".join(adf_to_text(x) for x in filhos)
    return str(adf)

def preparar(pasta_app, key):
    pasta_worktree = RAIZ / Path(pasta_app).name / key
    pasta_app = Path(pasta_app)
    if not (pasta_app / ".git").exists():
        raise SdlcErro("app sem git")
    if not pasta_worktree.exists():
        subprocess.run(["git", "-C", str(pasta_app), "worktree", "prune"], check=False)
        subprocess.run(["git", "-C", str(pasta_app), "worktree", "add", "-B", f"esteira/{key}", str(pasta_worktree)], check=True)
    return pasta_worktree

def limpar_pycache(worktree):
    """Apaga bytecode do worktree. O .pyc guarda o mtime em segundos: modelo que corrige 3 -> 9 no mesmo segundo
    (mesmo tamanho) faz o Python importar o código velho e o aceite aprovar o que está errado (12/12/2026)."""
    for pycache in Path(worktree).rglob("__pycache__"):
        shutil.rmtree(pycache, ignore_errors=True)
    for pyc in Path(worktree).rglob("*.pyc"):
        try:
            pyc.unlink()
        except OSError:
            pass


def _comando_com_venv(comando, pasta_app):
    """O worktree não tem o .venv da app (não é versionado). Troca `.venv/bin/...` pelo venv da pasta da app."""
    if not pasta_app:
        return comando
    m = re.match(r"^([.]venv)/bin/", comando)
    if not m:
        return comando
    venv = Path(pasta_app) / m.group(1)
    return f"{venv}/bin/" + comando[len(m.group(0)):]


def testar(worktree, comando, pasta_app=None):
    """Roda o aceite com ambiente mínimo: o código do modelo não herda ADMIN_TOKEN/INTERNAL_TOKEN/Jira."""
    limpar_pycache(worktree)
    comando = _comando_com_venv(comando, pasta_app)
    cache = tempfile.mkdtemp(prefix="sdlc-pycache-")
    env = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin",
        "HOME": str(worktree),
        "TMPDIR": tempfile.gettempdir(),
        "LANG": "C.UTF-8",
        "PYTHONPATH": "",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPYCACHEPREFIX": cache,
    }
    start_time = time.time()
    try:
        result = subprocess.run(comando, shell=True, cwd=worktree, capture_output=True, text=True, timeout=600,
                                env=env)
        return {"ok": result.returncode == 0, "saida": result.stdout[-50000:] + result.stderr[-50000:],
                "segundos": time.time() - start_time}
    except subprocess.TimeoutExpired:
        return {"ok": False, "saida": "timeout", "segundos": time.time() - start_time}
    finally:
        shutil.rmtree(cache, ignore_errors=True)

def diff(worktree):
    subprocess.run(["git", "add", "-A", "--", ".", ":(exclude,glob)**/__pycache__/**", ":(exclude,glob)**/*.pyc"], cwd=worktree, check=True)
    result = subprocess.run(["git", "diff", "--cached", "HEAD"], cwd=worktree, capture_output=True, text=True)
    return result.stdout

def limpar(pasta_app, key):
    pasta_worktree = RAIZ / Path(pasta_app).name / key
    subprocess.run(["git", "-C", str(pasta_app), "worktree", "remove", "--force", str(pasta_worktree)], check=False)
    subprocess.run(["git", "-C", str(pasta_app), "branch", "-D", f"esteira/{key}"], check=False)

def escrever(worktree, permitidos, arquivos):
    for caminho, conteudo in arquivos.items():
        if caminho not in permitidos or os.path.isabs(caminho) or ".." in Path(caminho).parts:
            raise SdlcErro(f"caminho inválido: {caminho}")
        alvo = Path(worktree) / caminho
        if alvo.is_symlink():
            raise SdlcErro(f"caminho inválido: {caminho}")
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(conteudo)
    limpar_pycache(worktree)
