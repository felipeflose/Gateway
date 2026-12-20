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
_NON_APP_LABELS = {"sdlc", "pronto-para-ia", "auto-melhoria", "aguarda-r2", "aguarda-grandes", "executor"}
_NIVEL_MAP = {"1": "junior", "junior": "junior", "2": "pleno", "pleno": "pleno", "3": "senior", "senior": "senior"}


class SdlcErro(Exception): pass


class InfraFilaErro(RuntimeError):
    """Falha de infraestrutura da fila (SSD, RAM, Ollama, teto de contexto) que não é erro do código."""


def normalizar_nivel(raw: str | None) -> str:
    t = (raw or "pleno").strip().lower().replace("ú", "u").replace("ê", "e")
    return _NIVEL_MAP.get(t, "pleno")


def dividir_arquivos(raw: str | None, *, manter_anotacao: bool = False) -> list[str]:
    """Divide lista de arquivos separada por vírgula sem quebrar vírgulas dentro de parênteses."""
    if not raw:
        return []
    partes, buf, depth = [], [], 0
    for ch in raw:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            partes.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if buf:
        partes.append("".join(buf))
    out = []
    for item in partes:
        s = item.strip() if manter_anotacao else re.sub(r"\([^)]*\)", "", item).strip()
        s = s.strip("`").strip()
        if s:
            out.append(s)
    return out


def _resolver_app(labels: list[str], parent_key: str | None = None) -> str | None:
    try:
        rows = db.query("SELECT name, manifest FROM apps WHERE status != 'removida'")
    except Exception:
        rows = []
    sdlc_apps: dict[str, dict] = {}
    for r in rows:
        try:
            import json as _json
            m = _json.loads(r["manifest"] or "{}")
        except Exception:
            m = {}
        if isinstance(m, dict) and m.get("sdlc"):
            sdlc_apps[r["name"].lower()] = m
    for lb in labels or []:
        low = str(lb).strip().lower()
        if low in sdlc_apps:
            return low
    if parent_key:
        for nome, m in sdlc_apps.items():
            if (m.get("jira_epic") or "").upper() == parent_key.upper():
                return nome
            parents = (m.get("jira") or {}).get("parents") or []
            if any(str(p).upper() == parent_key.upper() for p in parents):
                return nome
    if not sdlc_apps:
        return next((str(lb).strip().lower() for lb in (labels or []) if str(lb).strip().lower() not in _NON_APP_LABELS), None)
    return None


def cards_prontos(buscar=None):
    base = os.environ.get("GATEWAY_JIRA_URL", "https://feelipflose.atlassian.net")
    email = os.environ.get("GATEWAY_JIRA_EMAIL")
    token = os.environ.get("GATEWAY_JIRA_TOKEN")
    jql = 'labels = "pronto-para-ia" AND statusCategory = "To Do" ORDER BY created'
    issues = buscar(jql) if buscar else requests.get(base + "/rest/api/3/search/jql", params={"jql": jql, "fields": "labels,description,parent"}, auth=(email, token), timeout=30).json()["issues"]
    cards = []
    for issue in issues:
        fields = issue.get("fields") or {}
        labels = fields.get("labels") or []
        parent_key = (fields.get("parent") or {}).get("key")
        app = _resolver_app(labels, parent_key)
        if not app:
            cards.append({"key": issue["key"], "erro": "falta app"})
            continue
        desc = adf_to_text(fields.get("description"))
        spec = _campo(desc, "Spec")
        aceite = _campo(desc, "Aceite")
        arquivos = _campo(desc, "Arquivos")
        pedido = _campo(desc, "Pedido")
        if not spec or not aceite or not arquivos:
            cards.append({"key": issue["key"], "erro": f"falta {', '.join(filter(None, ['Spec', 'Aceite', 'Arquivos'] if not spec else ['Aceite', 'Arquivos'] if not aceite else ['Arquivos']))}"})
            continue
        nivel = normalizar_nivel(_campo(desc, "Nível"))
        cards.append({"key": issue["key"], "app": app, "spec": spec, "aceite": aceite.strip("`"), "arquivos": dividir_arquivos(arquivos), "pedido": pedido, "descricao": desc, "nivel": nivel})
    return cards

def _campo(descricao, nome):
    match = re.search(rf"^\s*(?:\*\*)?{nome}:(?:\*\*)?[ \t]*(.+)$", descricao, re.M | re.IGNORECASE)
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
    
    # Remove worktree if it exists but is corrupted
    if pasta_worktree.exists():
        # Check if it's a valid worktree
        try:
            subprocess.run(["git", "-C", str(pasta_app), "worktree", "list"], check=True, capture_output=True, text=True, timeout=10)
        except subprocess.CalledProcessError:
            # Clean up corrupted worktree
            subprocess.run(["git", "-C", str(pasta_app), "worktree", "remove", "--force", str(pasta_worktree)], check=False)
            subprocess.run(["git", "-C", str(pasta_app), "branch", "-D", f"esteira/{key}"], check=False)
            pasta_worktree = RAIZ / Path(pasta_app).name / key
    
    if not pasta_worktree.exists():
        # Prune stale worktrees first
        subprocess.run(["git", "-C", str(pasta_app), "worktree", "prune"], check=False, capture_output=True, timeout=30)
        # Add worktree with better error handling
        try:
            result = subprocess.run(
                ["git", "-C", str(pasta_app), "worktree", "add", "-B", f"esteira/{key}", str(pasta_worktree)],
                check=True, capture_output=True, text=True, timeout=60
            )
        except subprocess.CalledProcessError as e:
            # If worktree add fails, try to clean up and retry once
            subprocess.run(["git", "-C", str(pasta_app), "worktree", "remove", "--force", str(pasta_worktree)], check=False)
            subprocess.run(["git", "-C", str(pasta_app), "branch", "-D", f"esteira/{key}"], check=False)
            try:
                subprocess.run(
                    ["git", "-C", str(pasta_app), "worktree", "add", "-B", f"esteira/{key}", str(pasta_worktree)],
                    check=True, capture_output=True, text=True, timeout=60
                )
            except subprocess.CalledProcessError as e2:
                raise SdlcErro(f"falha ao criar worktree para {key}: {e2.stderr.strip()[:200]}")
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
        result = subprocess.run(["/bin/sh", "-c", comando], cwd=worktree, capture_output=True, text=True, timeout=600,
                                env=env)
        saida = result.stdout[-50000:] + result.stderr[-50000:]
        ok = result.returncode == 0
        if "pytest" in comando:
            low = saida.lower()
            tem_passed = bool(re.search(r"\b\d+\s+passed\b", low))
            tem_skip_sem_pass = bool(re.search(r"\b\d+\s+skipped\b", low)) and not tem_passed
            if "no tests ran" in low or tem_skip_sem_pass:
                ok = False
                saida = saida.rstrip() + "\nACEITE INVÁLIDO: nenhum teste executou/passou (0 passed / skipped). Verifique o arquivo de teste e as definições exigidas."
        if not ok and not saida.strip():
            saida = f"comando falhou (exit {result.returncode}) sem saída: {comando}"
        return {"ok": ok, "saida": saida, "segundos": time.time() - start_time}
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
    subprocess.run(["git", "-C", str(pasta_app), "worktree", "remove", "--force", str(pasta_worktree)], check=False, capture_output=True)
    subprocess.run(["git", "-C", str(pasta_app), "worktree", "prune"], check=False, capture_output=True)
    subprocess.run(["git", "-C", str(pasta_app), "branch", "-D", f"esteira/{key}"], check=False, capture_output=True)


def limpar_orfaos(pasta_app, *, ignorar_keys: set[str] | None = None) -> dict[str, int]:
    """Remove worktrees e branches `esteira/*` antigos já mergeados no HEAD e sem alterações locais."""
    ignorar = set(ignorar_keys or ())
    pasta = Path(pasta_app)
    sub_raiz = (RAIZ / pasta.name).resolve()
    wt_rm = 0
    br_rm = 0

    try:
        out = subprocess.run(
            ["git", "-C", str(pasta), "worktree", "list", "--porcelain"],
            capture_output=True, text=True, timeout=10, check=True,
        ).stdout
    except Exception:
        return {"worktrees_removidos": 0, "branches_removidas": 0}

    itens: list[dict[str, str]] = []
    cur: dict[str, str] = {}
    for ln in out.splitlines():
        if not ln.strip():
            if cur:
                itens.append(cur)
                cur = {}
            continue
        k, _, v = ln.partition(" ")
        cur[k] = v.strip()
    if cur:
        itens.append(cur)

    for wt in itens[1:]:
        wt_path_raw = wt.get("worktree", "")
        if not wt_path_raw:
            continue
        wt_path = Path(wt_path_raw).resolve()
        if sub_raiz not in wt_path.parents:
            continue
        ref = wt.get("branch", "")
        branch = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ""
        if not branch.startswith("esteira/"):
            continue
        k = branch[len("esteira/"):]
        if k in ignorar:
            continue
        anc = subprocess.run(["git", "-C", str(pasta), "merge-base", "--is-ancestor", f"refs/heads/{branch}", "HEAD"], capture_output=True)
        if anc.returncode != 0:
            continue
        if wt_path.exists():
            st = subprocess.run(["git", "-C", str(wt_path), "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
            if st:
                continue
        rm = subprocess.run(["git", "-C", str(pasta), "worktree", "remove", str(wt_path)], capture_output=True)
        if rm.returncode == 0:
            wt_rm += 1

    subprocess.run(["git", "-C", str(pasta), "worktree", "prune"], check=False, capture_output=True)

    # Descobre quais branches ainda ficaram presas em worktrees preservados
    presas: set[str] = set()
    try:
        out2 = subprocess.run(["git", "-C", str(pasta), "worktree", "list", "--porcelain"], capture_output=True, text=True, timeout=10).stdout
        for ln in out2.splitlines():
            if ln.startswith("branch refs/heads/"):
                presas.add(ln[len("branch refs/heads/"):].strip())
    except Exception:
        pass

    merged = subprocess.run(
        ["git", "-C", str(pasta), "branch", "--merged", "HEAD", "--format=%(refname:short)", "--list", "esteira/*"],
        capture_output=True, text=True,
    )
    for b in merged.stdout.splitlines():
        b = b.strip()
        if not b or not b.startswith("esteira/") or b in presas:
            continue
        if b[len("esteira/"):] in ignorar:
            continue
        r = subprocess.run(["git", "-C", str(pasta), "branch", "-d", b], capture_output=True)
        if r.returncode == 0:
            br_rm += 1

    return {"worktrees_removidos": wt_rm, "branches_removidas": br_rm}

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
