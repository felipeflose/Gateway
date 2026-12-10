import re
import os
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
    match = re.search(rf"\*\*{nome}:\*\*\s*(.+)", descricao)
    return match.group(1).strip() if match else None

def adf_to_text(adf):
    def _junte_textos(nodos):
        return "\n".join(node["text"] for node in nodos if node["type"] == "text")
    if isinstance(adf, dict):
        return adf_to_text(adf["content"])
    elif isinstance(adf, list):
        return "\n".join(_junte_textos(nodo) for nodo in adf)
    return adf

def preparar(pasta_app, key):
    pasta_worktree = RAIZ / Path(pasta_app).name / key
    pasta_app = Path(pasta_app)
    if not (pasta_app / ".git").exists():
        raise SdlcErro("app sem git")
    if not pasta_worktree.exists():
        subprocess.run(["git", "-C", str(pasta_app), "worktree", "prune"], check=False)
        subprocess.run(["git", "-C", str(pasta_app), "worktree", "add", "-B", f"esteira/{key}", str(pasta_worktree)], check=True)
    return pasta_worktree

def testar(worktree, comando):
    comando = f"{os.environ.get('PYTHONPATH', '')} {comando}"
    start_time = time.time()
    try:
        result = subprocess.run(comando, shell=True, cwd=worktree, capture_output=True, text=True, timeout=600)
        return {"ok": result.returncode == 0, "saida": result.stdout[-50000:] + result.stderr[-50000:], "segundos": time.time() - start_time}
    except subprocess.TimeoutExpired:
        return {"ok": False, "saida": "timeout", "segundos": time.time() - start_time}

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
