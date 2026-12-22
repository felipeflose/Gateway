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
LABEL_IRIS_PRIORIDADE = "iris/prioridade-total"
_SDLC_APP_LABEL_RE = re.compile(r"^sdlc/([a-z0-9_-]+)/pronto-para-ia$", re.I)
_NON_APP_LABELS = {
    "sdlc",
    "pronto-para-ia",
    "auto-melhoria",
    "aguarda-r2",
    "aguarda-grandes",
    "executor",
    LABEL_IRIS_PRIORIDADE,
}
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


def extrair_app_label(label: str) -> str | None:
    """Extrai `<app>` da label composta `sdlc/<app>/pronto-para-ia` (ignora `sdlc/iris/pronto-para-ia`)."""
    m = _SDLC_APP_LABEL_RE.fullmatch(str(label or "").strip())
    if not m:
        return None
    app_nome = m.group(1).strip().lower()
    return None if app_nome == "iris" else app_nome


def tem_label_execucao(labels: list[str]) -> bool:
    """True se o card tem `pronto-para-ia` ou `sdlc/<app>/pronto-para-ia`."""
    for lb in labels or []:
        low = str(lb).strip().lower()
        if low == "pronto-para-ia" or extrair_app_label(low):
            return True
    return False


def eh_label_iris(labels: list[str]) -> bool:
    return any(str(lb).strip().lower() == LABEL_IRIS_PRIORIDADE for lb in (labels or []))


def _key_num(key: str) -> int:
    m = re.search(r"-(\d+)$", str(key or ""))
    return int(m.group(1)) if m else 0


def _created_ts(val: str | None) -> float:
    if not val:
        return 0.0
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(val).replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def _labels_execucao_sdlc() -> list[str]:
    nomes = {"gateway", "falador", "investigador", "pilulas", "obsidian-graph"}
    try:
        rows = db.query("SELECT name, manifest FROM apps WHERE status != 'removida'")
        for r in rows:
            if '"sdlc"' in str(r.get("manifest") or ""):
                nomes.add(str(r["name"]).strip().lower())
    except Exception:
        pass
    return [f"sdlc/{n}/pronto-para-ia" for n in sorted(nomes)]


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
        app_comp = extrair_app_label(low)
        if app_comp and app_comp in sdlc_apps:
            return app_comp
    if parent_key:
        for nome, m in sdlc_apps.items():
            if (m.get("jira_epic") or "").upper() == parent_key.upper():
                return nome
            parents = (m.get("jira") or {}).get("parents") or []
            if any(str(p).upper() == parent_key.upper() for p in parents):
                return nome
    if not sdlc_apps:
        for lb in labels or []:
            app_comp = extrair_app_label(str(lb))
            if app_comp:
                return app_comp
        return next(
            (
                str(lb).strip().lower()
                for lb in (labels or [])
                if str(lb).strip().lower() not in _NON_APP_LABELS and not _SDLC_APP_LABEL_RE.fullmatch(str(lb).strip())
            ),
            None,
        )
    return None


def cards_prontos(buscar=None):
    base = os.environ.get("GATEWAY_JIRA_URL", "https://feelipflose.atlassian.net")
    email = os.environ.get("GATEWAY_JIRA_EMAIL")
    token = os.environ.get("GATEWAY_JIRA_TOKEN")
    labels_exec = ["pronto-para-ia", *_labels_execucao_sdlc()]
    in_clause = ", ".join(f'"{lb}"' for lb in labels_exec)
    jql = (
        f'((labels in ({in_clause}) AND statusCategory = "To Do") '
        f'OR (labels = "{LABEL_IRIS_PRIORIDADE}" AND statusCategory != Done AND issuetype != Epic)) '
        f'ORDER BY created'
    )
    issues = buscar(jql) if buscar else requests.get(
        base + "/rest/api/3/search/jql",
        params={"jql": jql, "fields": "summary,labels,description,parent,status,issuetype,created,priority"},
        auth=(email, token),
        timeout=30,
    ).json()["issues"]
    cards = []
    _STATUS_BLOQUEADOS_ESTEIRA = {"em revisão", "em revisao", "em análise", "em analise", "concluído", "concluido", "done"}
    _PRIO_MAP = {"highest": 4, "high": 3, "medium": 2, "low": 1, "lowest": 0}
    for idx, issue in enumerate(issues or []):
        fields = issue.get("fields") or {}
        if str((fields.get("issuetype") or {}).get("name") or "").strip().lower() == "epic":
            continue
        status_nome = str((fields.get("status") or {}).get("name") or "").strip().lower()
        if status_nome in _STATUS_BLOQUEADOS_ESTEIRA:
            continue
        labels = list(fields.get("labels") or [])
        parent_key = (fields.get("parent") or {}).get("key")
        iris_prio = eh_label_iris(labels)
        if not tem_label_execucao(labels) and not iris_prio:
            continue
        app = _resolver_app(labels, parent_key)
        tem_app_composta = any(extrair_app_label(lb) for lb in labels)
        if not app:
            item_err: dict = {"key": issue["key"], "erro": "falta app", "_idx": idx}
            if iris_prio or tem_app_composta:
                item_err["labels"] = labels
                item_err["iris_prioridade"] = iris_prio
            cards.append(item_err)
            continue
        desc = adf_to_text(fields.get("description"))
        spec = _campo(desc, "Spec")
        aceite = _campo(desc, "Aceite")
        arquivos = _campo(desc, "Arquivos")
        pedido = _campo(desc, "Pedido")
        if not spec or not aceite or not arquivos:
            item_inc: dict = {
                "key": issue["key"],
                "app": app,
                "_idx": idx,
                "erro": f"falta {', '.join(filter(None, ['Spec', 'Aceite', 'Arquivos'] if not spec else ['Aceite', 'Arquivos'] if not aceite else ['Arquivos']))}",
            }
            if iris_prio or tem_app_composta:
                item_inc["labels"] = labels
                item_inc["iris_prioridade"] = iris_prio
            cards.append(item_inc)
            continue

        zeus_ok = True
        zeus_motivo = ""
        if iris_prio:
            try:
                from . import zeus
                z = zeus.confirmar_prioridade_iris(issue, app=app)
                zeus_ok = bool(z.get("aprovada"))
                zeus_motivo = str(z.get("motivo") or "")
            except Exception:
                zeus_ok = True

        nivel = normalizar_nivel(_campo(desc, "Nível"))
        modelo_sug = _campo(desc, "Modelo")
        if modelo_sug:
            modelo_sug = modelo_sug.strip("`").strip()
        prio_nome = str((fields.get("priority") or {}).get("name") or "medium").strip().lower()
        card_out: dict = {
            "key": issue["key"],
            "app": app,
            "spec": spec,
            "aceite": aceite.strip("`"),
            "arquivos": dividir_arquivos(arquivos),
            "pedido": pedido,
            "descricao": desc,
            "nivel": nivel,
            "_prio_rank": _PRIO_MAP.get(prio_nome, 2),
            "_created_ts": _created_ts(fields.get("created")),
            "_key_num": _key_num(issue["key"]),
            "_idx": idx,
        }
        if modelo_sug:
            card_out["modelo_sugerido"] = modelo_sug
        if iris_prio or tem_app_composta:
            card_out["labels"] = labels
        if iris_prio:
            card_out["iris_prioridade"] = bool(zeus_ok)
            card_out["zeus_rebaixada"] = bool(not zeus_ok)
            card_out["zeus_motivo"] = zeus_motivo
        cards.append(card_out)

    def _ordem(c: dict) -> tuple:
        if c.get("iris_prioridade") and not c.get("zeus_rebaixada"):
            return (0, -int(c.get("_prio_rank", 2)), -float(c.get("_created_ts", 0.0)), -int(c.get("_key_num", 0)))
        return (1, int(c.get("_idx", 0)), 0, 0)

    cards.sort(key=_ordem)
    for c in cards:
        for k_tmp in ("_prio_rank", "_created_ts", "_key_num", "_idx"):
            c.pop(k_tmp, None)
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
            txt = adf.get("text", "")
            for mark in adf.get("marks") or ():
                if isinstance(mark, dict) and mark.get("type") == "link":
                    href = str((mark.get("attrs") or {}).get("href") or "").strip()
                    if href and href not in txt:
                        txt = f"{txt} ({href})" if txt.strip() else href
            return txt
        elif tipo in ("inlineCard", "blockCard", "embedCard"):
            return str((adf.get("attrs") or {}).get("url") or "")
        elif tipo == "hardBreak":
            return "\n"
        filhos = adf.get("content") or []
        if tipo in ("paragraph", "heading", "codeBlock"):
            return "".join(adf_to_text(x) for x in filhos)
        else:
            return "\n".join(adf_to_text(x) for x in filhos)
    return str(adf)

def _worktree_prune(pasta_app: Path, *, timeout: int = 90, tentativas: int = 3, backoff_s: float = 1.0) -> bool:
    """Executa `git worktree prune` com timeout ampliado e retry com backoff exponencial."""
    for tentativa in range(tentativas):
        try:
            r = subprocess.run(
                ["git", "-C", str(pasta_app), "worktree", "prune"],
                check=False, capture_output=True, text=True, timeout=timeout,
            )
            if r.returncode == 0:
                return True
        except subprocess.TimeoutExpired:
            pass
        if tentativa < tentativas - 1:
            time.sleep(backoff_s * (2 ** tentativa))
    return False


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
        _worktree_prune(pasta_app)
        # Add worktree with better error handling
        try:
            result = subprocess.run(
                ["git", "-C", str(pasta_app), "worktree", "add", "-B", f"esteira/{key}", str(pasta_worktree)],
                check=True, capture_output=True, text=True, timeout=60
            )
        except subprocess.CalledProcessError as e:
            # If worktree add fails, try to clean up and retry once
            subprocess.run(["git", "-C", str(pasta_app), "worktree", "remove", "--force", str(pasta_worktree)], check=False)
            _worktree_prune(pasta_app)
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
    _worktree_prune(Path(pasta_app))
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

    _worktree_prune(pasta)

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
