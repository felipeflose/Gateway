"""Infraestrutura compartilhada da Maturidade 0–5 (leitor PG seguro, varredura de repo, cálculo e persistência)."""
from __future__ import annotations

import logging
import ast
import importlib.util
import json
import os
import re
import socket
import subprocess
import time
from pathlib import Path
from typing import Any

from .. import ai_queue, db, demeter, egide, panteao, playbooks, procs, prometeu, registry, semideuses, talos_apps

IGNORAR_DIRS = {
    ".git", ".venv", "venv", "venv312", "env", "site-packages", "node_modules", "__pycache__",
    ".pytest_cache", ".claude", ".sdlc", ".antigravitycli", "dist", "build", "data",
}

def fonte(pasta: Path, rel: str) -> Path:
    """Caminho do código que realmente roda: a esteira mora no repo `sdlc` e aqui ficam só os apelidos."""
    local = pasta / rel
    nome = Path(rel).name
    if not (nome.endswith(".py") and nome.startswith(("sdlc", "test_sdlc"))):
        return local
    apelido = pasta / "gateway" / "sdlc.py"
    if not apelido.is_file() or "from sdlc import" not in apelido.read_text(errors="ignore"):
        return local
    spec = importlib.util.find_spec("sdlc")
    if not spec or not spec.origin:
        return local
    pacote = Path(spec.origin).parent
    if rel.startswith("tests/"):
        return local if local.is_file() else pacote.parent / "tests" / nome
    if local.is_file() and "from sdlc import" in local.read_text(errors="ignore"):
        return pacote / nome
    return local


NIVEIS_MATURIDADE: tuple[dict[str, Any], ...] = (
    {"nivel": 0, "min_pct": 0.0,  "max_pct": 19.99, "nome": "Embrionário",  "cor": "#ef4444", "icone": "🌑", "resumo": "Sem fundação operacional mínima (offline, sem manifesto/testes/banco)."},
    {"nivel": 1, "min_pct": 20.0, "max_pct": 39.99, "nome": "Inicial",      "cor": "#f97316", "icone": "🌒", "resumo": "App registrada e funcionando localmente, ainda com pouca governança."},
    {"nivel": 2, "min_pct": 40.0, "max_pct": 59.99, "nome": "Gerenciado",   "cor": "#f59e0b", "icone": "🌓", "resumo": "Integrada ao Gateway (Fila IA, banco, WhatsApp), mas com lacunas de testes/segurança."},
    {"nivel": 3, "min_pct": 60.0, "max_pct": 74.99, "nome": "Definido",     "cor": "#38bdf8", "icone": "🌔", "resumo": "Testes automatizados, SDLC/Odisseu, segurança e banco em padrão repetível."},
    {"nivel": 4, "min_pct": 75.0, "max_pct": 89.99, "nome": "Controlado",   "cor": "#22c55e", "icone": "🌕", "resumo": "Métricas quantitativas no verde, baixa falha de IA/auditoria e dados íntegros."},
    {"nivel": 5, "min_pct": 90.0, "max_pct": 100.0, "nome": "Otimizado",    "cor": "#a855f7", "icone": "🌟", "resumo": "Autonomia N1 plena, zero erros críticos, segurança 100% e governança exemplar."},
)

MAPA_BANCO_APP = {
    "gateway": "gateway_db",
    "falador": "falador_db",
    "investigador": "investigador_db",
    "obsidian-graph": "obsidian_graph_db",
    "pilulas": "pilulas_db",
}


def classificar_nivel(nota_pct: float) -> dict[str, Any]:
    """Converte a nota (0..100%) no nível de maturidade de 0 a 5 com metadados e meta do próximo nível."""
    pct = max(0.0, min(100.0, round(float(nota_pct or 0.0), 1)))
    escolhido = NIVEIS_MATURIDADE[0]
    for nv in NIVEIS_MATURIDADE:
        if pct >= nv["min_pct"]:
            escolhido = nv
    prox = next((n for n in NIVEIS_MATURIDADE if n["nivel"] == escolhido["nivel"] + 1), None)
    falta_pct = round(max(0.0, prox["min_pct"] - pct), 1) if prox else 0.0
    return {
        "nivel_int": int(escolhido["nivel"]),
        "nivel_float": round(pct / 20.0, 2),
        "nome": escolhido["nome"],
        "icone": escolhido["icone"],
        "cor": escolhido["cor"],
        "resumo": escolhido["resumo"],
        "proximo_nivel": prox["nivel"] if prox else None,
        "proximo_nome": prox["nome"] if prox else "Nível máximo atingido",
        "falta_pct": falta_pct,
    }


def metrica(
    prefixo: str,
    idx: int,
    dim: str,
    mid: str,
    nome: str,
    valor: Any,
    meta: str,
    ok: bool,
    o_que_e: str,
    por_que_importa: str,
    como_subir: str,
    *,
    nivel_exigido: int = 2,
    warn: bool = False,
) -> dict[str, Any]:
    st = "ok" if ok else ("warn" if warn else "bad")
    cod = f"{prefixo}-{idx:03d}" if prefixo else f"M{idx:03d}"
    return {
        "codigo": cod,
        "id": mid,
        "dimensao": dim,
        "nome": nome,
        "valor": str(valor),
        "meta": meta,
        "ok": bool(ok),
        "pontos": 1.0 if ok else (0.5 if warn else 0.0),
        "status": st,
        "nivel_exigido": nivel_exigido,
        "o_que_e": o_que_e,
        "por_que_importa": por_que_importa,
        "como_subir": como_subir,
    }


class Coletor:
    """Auxiliar para montar exatamente 100 métricas sem erro de índice ou duplicidade."""

    def __init__(self, prefixo: str) -> None:
        self.prefixo = prefixo
        self.itens: list[dict[str, Any]] = []

    def add(
        self,
        dim: str,
        mid: str,
        nome: str,
        val: Any,
        meta: str,
        ok: bool,
        oqe: str,
        pqi: str,
        cs: str,
        nv: int = 2,
        warn: bool = False,
    ) -> None:
        self.itens.append(
            metrica(
                self.prefixo,
                len(self.itens) + 1,
                dim,
                mid,
                nome,
                val,
                meta,
                ok,
                oqe,
                pqi,
                cs,
                nivel_exigido=nv,
                warn=warn,
            )
        )


class PgAppReader:
    """Leitor somente-leitura de bancos PostgreSQL por app; nunca acessa Postgres real em testes SQLite."""

    def __init__(self, dbname: str) -> None:
        self.dbname = dbname
        self._conn = None
        self._tables: set[str] | None = None
        if not db.usando_postgres():
            return
        try:
            import psycopg2  # type: ignore

            self._conn = psycopg2.connect(
                dbname=dbname,
                connect_timeout=2,
                options="-c statement_timeout=2000",
            )
            self._conn.set_session(readonly=True, autocommit=True)
        except Exception:
            self._conn = None

    @property
    def conectado(self) -> bool:
        return self._conn is not None

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def __enter__(self) -> "PgAppReader":
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def tables(self) -> set[str]:
        if self._tables is not None:
            return self._tables
        if not self._conn:
            self._tables = set()
            return self._tables
        try:
            with self._conn.cursor() as cur:
                cur.execute(
                    "SELECT tablename FROM pg_tables WHERE schemaname='public' "
                    "UNION SELECT viewname FROM pg_views WHERE schemaname='public'"
                )
                self._tables = {str(r[0]) for r in cur.fetchall()}
        except Exception:
            self._tables = set()
        return self._tables

    def table_exists(self, tab: str) -> bool:
        return tab in self.tables()

    def scalar(self, sql: str, params: tuple = (), default: Any = 0) -> Any:
        if not self._conn:
            return default
        try:
            with self._conn.cursor() as cur:
                cur.execute(sql, params or None)
                row = cur.fetchone()
                if not row or row[0] is None:
                    return default
                return row[0]
        except Exception as e:
            logging.getLogger(__name__).warning("consulta de métrica falhou: %s | %s", e, sql[:120])
            return default

    def one(self, sql: str, params: tuple = ()) -> dict[str, Any]:
        if not self._conn:
            return {}
        try:
            with self._conn.cursor() as cur:
                cur.execute(sql, params or None)
                row = cur.fetchone()
                if not row:
                    return {}
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
        except Exception:
            return {}

    def rows(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        """Todas as linhas. Ao contrário de `one`/`scalar`, a falha aparece: quem lê precisa saber que não leu."""
        with self._conn.cursor() as cur:
            cur.execute(sql, params or None)
            cols = [d[0] for d in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    def count(self, tab: str, where: str = "", params: tuple = ()) -> int:
        if not self.table_exists(tab):
            return 0
        from psycopg2 import sql  # type: ignore
        q_obj = sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(tab))
        if where:
            q_obj = sql.SQL("{} WHERE {}").format(q_obj, sql.SQL(where))  # nosec B608 - filtros literais internos
        try:
            with self._conn.cursor() as cur:
                cur.execute(q_obj, params or None)   # () faria o % de um LIKE virar parâmetro
                row = cur.fetchone()
                return int(row[0] or 0) if row else 0
        except Exception as e:     # sem o aviso, coluna de tipo errado vira zero para sempre
            logging.getLogger(__name__).warning("contagem de métrica falhou em %s: %s", tab, e)
            return 0


def porta_aberta(porta: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", int(porta)), timeout=0.25):
            return True
    except OSError:
        return False


def snapshot_processos_rapido() -> dict[str, Any]:
    """Lê apenas `launchctl list` (~20ms, sem `lsof`) para checar labels/PIDs vivos."""
    try:
        jobs = procs.launchd_jobs()
    except Exception:
        jobs = []
    return {"jobs": jobs}


def snapshots_compartilhados() -> tuple[dict, dict]:
    p_snap = snapshot_processos_rapido()
    try:
        dem_s = demeter.coletar_saude()
    except Exception:
        dem_s = {}
    return p_snap, dem_s


def _executa_perigoso(txt: str, rx) -> bool:
    """`shell=True` ou `eval(input(...))` de verdade, no código: citado num texto, num prompt ou num comentário não conta."""
    try:
        arvore = ast.parse(txt)
    except (SyntaxError, ValueError):
        return bool(rx.search(txt))          # não dá para ler o código: vale o texto
    for no in ast.walk(arvore):
        if not isinstance(no, ast.Call):
            continue
        if any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True for k in no.keywords):
            return True
        if isinstance(no.func, ast.Name) and no.func.id == "eval" and any(
                isinstance(a, ast.Call) and isinstance(a.func, ast.Name) and a.func.id == "input" for a in no.args):
            return True
    return False


_URL_OLLAMA = re.compile(r"ollama\w*url|url\w*ollama", re.I)
_CLIENTES_HTTP = {"requests", "req", "httpx", "session", "s", "client", "sess"}
_ROTAS_DE_LEITURA = ("/api/tags", "/api/ps", "/api/show", "/api/version")   # consultar não gasta memória


def _chama_direto(txt: str, rx) -> bool:
    """Há um `requests.post`/`urlopen` indo gerar no Ollama? Não conta: a URL passada ao cliente da fila
    (`direct_post`, `ollama_post`, `gateway_llm.post`), consulta de estado, nem o módulo que pede licença à
    fila antes (`request_permit`/`permit`, o caminho autorizado de uso direto)."""
    try:
        arvore = ast.parse(txt)
    except (SyntaxError, ValueError):
        return bool(rx.search(txt))
    if any(isinstance(n, ast.Attribute) and n.attr in ("request_permit", "permit") for n in ast.walk(arvore)):
        return False
    do_ollama = {
        getattr(alvo, "id", getattr(alvo, "attr", "")) for no in ast.walk(arvore) if isinstance(no, ast.Assign)
        for alvo in no.targets
        if any(isinstance(n, ast.Constant) and isinstance(n.value, str) and rx.search(n.value) for n in ast.walk(no.value))
    }

    def aponta(no) -> bool:
        if any(isinstance(n, ast.Constant) and isinstance(n.value, str) and any(r in n.value for r in _ROTAS_DE_LEITURA)
               for n in ast.walk(no)):
            return False
        for n in ast.walk(no):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and rx.search(n.value):
                return True
            nome = getattr(n, "id", getattr(n, "attr", "")) if isinstance(n, (ast.Name, ast.Attribute)) else ""
            if nome and (nome in do_ollama or _URL_OLLAMA.search(nome)):
                return True
        return False

    for no in ast.walk(arvore):
        if not isinstance(no, ast.Call):
            continue
        f = no.func
        http = (isinstance(f, ast.Attribute) and f.attr == "post" and getattr(f.value, "id", getattr(f.value, "attr", "")) in _CLIENTES_HTTP) \
            or getattr(f, "id", getattr(f, "attr", "")) in ("urlopen", "Request")
        if http and any(aponta(a) for a in [*no.args, *(k.value for k in no.keywords)]):
            return True
    return False


def varrer_repo(pasta: Path | None) -> dict[str, Any]:
    """Inspeciona o repositório em disco de forma rápida e segura (sem entrar em .venv/node_modules/.git)."""
    info: dict[str, Any] = {
        "existe": False, "py_files": 0, "test_files": 0, "linhas_total": 0, "maior_arquivo_linhas": 0,
        "maior_arquivo_nome": "", "tem_tests_dir": False, "tem_conftest": False, "tem_test_api": False,
        "tem_test_semideus": False, "tem_deps": False, "tem_readme": False, "tem_agents_doc": False,
        "tem_gitignore": False, "gitignore_env": False, "tem_manifest_file": False, "tem_venv": False,
        "tem_semideus_code": False, "tem_health_code": False, "usa_gateway_client": False,
        "chama_ollama_direto": False, "num_ctx_alto": False, "bind_publico": False,
        "padrao_perigoso": False, "destrutivo_codigo": False, "usa_getenv": False,
        "usa_logging": False, "usa_client_ref": False, "tem_logs_dir": False, "logs_mb": 0.0,
        "lixo_tmp": 0, "arquivo_gigante_git": 0, "estrutura_pastas": False, "tem_scripts_deploy": False,
        "git_ok": False, "git_commits_30d": 0, "git_commits_total": 0, "git_sujos": 0,
        "git_conflitos": 0, "env_rastreado_git": False, "segredo_hardcoded": False,
        "sql_concat_suspeito": False, "pasta_mb": 0.0, "json_soltos_raiz": 0,
    }
    if not pasta or not pasta.is_dir():
        return info

    info["existe"] = True
    info["tem_tests_dir"] = (pasta / "tests").is_dir()
    info["tem_conftest"] = (pasta / "tests" / "conftest.py").is_file()
    info["tem_deps"] = any((pasta / f).is_file() for f in ("requirements.txt", "pyproject.toml", "package.json"))
    info["tem_readme"] = (pasta / "README.md").is_file()
    info["tem_agents_doc"] = (pasta / "AGENTS.md").is_file() or (pasta / "CLAUDE.md").is_file() or (pasta / "docs").is_dir()
    info["tem_gitignore"] = (pasta / ".gitignore").is_file()
    if info["tem_gitignore"]:
        try:
            gi = (pasta / ".gitignore").read_text(errors="ignore")
            info["gitignore_env"] = ".env" in gi
        except OSError:
            pass
    info["tem_manifest_file"] = (pasta / "gateway.app.json").is_file() or (pasta / "app.json").is_file()
    info["tem_venv"] = any((pasta / d).is_dir() for d in (".venv", "venv", "venv312", "node_modules"))
    info["tem_logs_dir"] = (pasta / "logs").is_dir()
    info["estrutura_pastas"] = any((pasta / d).is_dir() for d in ("app", "core", "gateway", "src", "backend")) and info["tem_tests_dir"]
    info["tem_scripts_deploy"] = (pasta / "scripts").is_dir() or any(pasta.glob("*.plist")) or any(pasta.glob("run*.sh"))
    info["json_soltos_raiz"] = sum(
        1 for f in pasta.glob("*.json")
        if f.name not in ("gateway.app.json", "app.json", "package.json", "package-lock.json", "tsconfig.json")
    )

    if info["tem_logs_dir"]:
        try:
            b_logs = sum(f.stat().st_size for f in (pasta / "logs").rglob("*") if f.is_file() and not f.is_symlink())
            info["logs_mb"] = round(b_logs / (1024**2), 1)
        except OSError:
            pass

    # exige o "://": o nome da rota citado num texto ou numa checagem não é uma chamada
    rx_ollama_dir = re.compile(r"""://[^\s"']*11434/api/(generate|chat)""", re.I)
    rx_ctx_alto = re.compile(r'["\']num_ctx["\']\s*:\s*(16384|32768|65536)')
    rx_bind_pub = re.compile(r'host\s*=\s*["\']0\.0\.0\.0["\']|--host\s+0\.0\.0\.0')
    rx_perigo = re.compile(r"\beval\s*\([^)]*input|shell\s*=\s*True")
    rx_destr = re.compile(r"rm\s+-rf\s+/(\s|$)|git\s+push\s+--force")
    # exige o corpo do token: o prefixo sozinho é o próprio detector, não um segredo
    rx_secret = re.compile(r'(?:ATATT3xFfGF0[A-Za-z0-9_\-=]{20,}|sk-ant-api03-[A-Za-z0-9_\-]{20,}|ghp_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16})')
    rx_sql_f = re.compile(r'\.execute\(\s*f["\'](?:SELECT|UPDATE|DELETE|INSERT).*\{[^}]+\}.*WHERE', re.I)

    bytes_codigo = 0
    for root, dirs, files in os.walk(pasta):
        # repositório dentro do repositório (submódulo, biblioteca de terceiro) não é código desta app
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS and not (Path(root) / d / ".git").exists()]
        rel_root = Path(root).relative_to(pasta)
        in_tests = bool(rel_root.parts and rel_root.parts[0] == "tests")
        in_gen = bool(rel_root.parts and rel_root.parts[0] == "implemented_improvements")
        for fn in files:
            fp = Path(root) / fn
            try:
                sz = fp.stat().st_size
            except OSError:
                continue
            bytes_codigo += sz
            if fn.endswith((".tmp", ".bak")) or "-partial" in fn:
                info["lixo_tmp"] += 1
            if sz > 50 * 1024 * 1024:
                info["arquivo_gigante_git"] += 1
            if not fn.endswith(".py") or in_gen:
                continue
            if in_tests or fn.startswith("test_"):
                info["test_files"] += 1
                if "semideus" in fn.lower() or "gateway" in fn.lower():
                    info["tem_test_semideus"] = True
                try:
                    t_txt = fp.read_text(errors="ignore")[:25000]
                    if "TestClient" in t_txt or "httpx" in t_txt or "pytest" in t_txt or "unittest" in t_txt:
                        info["tem_test_api"] = True
                    if "/semideus" in t_txt or "semideus" in t_txt.lower():
                        info["tem_test_semideus"] = True
                except OSError:
                    pass
                continue

            info["py_files"] += 1
            try:
                txt = fp.read_text(errors="ignore")
            except OSError:
                continue
            linhas = txt.count("\n") + 1
            info["linhas_total"] += linhas
            if linhas > info["maior_arquivo_linhas"]:
                info["maior_arquivo_linhas"] = linhas
                info["maior_arquivo_nome"] = str(fp.relative_to(pasta))

            if "/semideus" in txt or "semideus_router" in txt or "semideus_blueprint" in txt or "semideus_endpoint" in txt:
                info["tem_semideus_code"] = True
            if '"/health"' in txt or "'/health'" in txt:
                info["tem_health_code"] = True
            if "gateway_client" in txt or "gateway_queue_client" in txt or "v1/ai/" in txt or "ai_queue" in txt:
                info["usa_gateway_client"] = True
            if fn not in ("ai_queue.py", "gateway_queue_client.py", "gateway_llm.py") and _chama_direto(txt, rx_ollama_dir):
                info["chama_ollama_direto"] = True
            if rx_ctx_alto.search(txt):
                info["num_ctx_alto"] = True
            if rx_bind_pub.search(txt):
                info["bind_publico"] = True
            if rx_perigo.search(txt) and fn not in ("sandbox_completa.py", "sdlc_seguranca.py") and _executa_perigoso(txt, rx_perigo):
                info["padrao_perigoso"] = True
            if rx_destr.search(txt) and fn not in ("odisseu.py", "sandbox_completa.py", "sdlc_seguranca.py", "maturidade_semideuses.py", "base.py"):
                info["destrutivo_codigo"] = True
            if "os.getenv" in txt or "os.environ" in txt:
                info["usa_getenv"] = True
            if "import logging" in txt or "logging.getLogger" in txt:
                info["usa_logging"] = True
            if "client_ref" in txt or "task_id" in txt:
                info["usa_client_ref"] = True
            if rx_secret.search(txt):
                info["segredo_hardcoded"] = True
            if rx_sql_f.search(txt) and "WHERE" in txt and "IN ({" not in txt and "WHERE \" +" not in txt:
                info["sql_concat_suspeito"] = True

    info["pasta_mb"] = round(bytes_codigo / (1024**2), 1)

    if (pasta / ".git").exists():
        info["git_ok"] = True
        try:
            r_tot = subprocess.run(["git", "-C", str(pasta), "rev-list", "--count", "HEAD"], capture_output=True, text=True, timeout=3)
            if r_tot.returncode == 0:
                info["git_commits_total"] = int(r_tot.stdout.strip() or 0)
            r_30 = subprocess.run(["git", "-C", str(pasta), "rev-list", "--count", "--since=30 days ago", "HEAD"], capture_output=True, text=True, timeout=3)
            if r_30.returncode == 0:
                info["git_commits_30d"] = int(r_30.stdout.strip() or 0)
            r_st = subprocess.run(["git", "-C", str(pasta), "status", "--porcelain"], capture_output=True, text=True, timeout=3)
            if r_st.returncode == 0:
                lns = [x for x in r_st.stdout.splitlines() if x.strip()]
                info["git_sujos"] = len(lns)
                info["git_conflitos"] = sum(1 for x in lns if x[:2] in ("UU", "AA", "DD", "DU", "UD"))
            r_env = subprocess.run(["git", "-C", str(pasta), "ls-files", ".env"], capture_output=True, text=True, timeout=3)
            if r_env.returncode == 0 and r_env.stdout.strip():
                info["env_rastreado_git"] = True
        except Exception:
            pass
    return info


def contexto_base_app(
    app: str,
    *,
    snap_procs: dict | None = None,
    snap_demeter: dict | None = None,
) -> dict[str, Any]:
    """Coleta dados oficiais no Gateway para qualquer Semideus (processos, IA, Deméter, Odisseu, Égide, Auditoria)."""
    now = time.time()
    reg = registry.get(app, todos=True)
    if not reg:
        raise ValueError(f"App '{app}' não encontrada no registro do Gateway")
    manifest = reg.get("manifest") or {}
    sdlc_cfg = manifest.get("sdlc") or {}
    ai_cfg = manifest.get("ai") or {}
    wa_cfg = manifest.get("whatsapp") or {}
    cat_cfg = manifest.get("catalog") or {}
    disk_cfg = manifest.get("disk") or {}
    procs_cfg = manifest.get("processes") or []

    pasta_str = sdlc_cfg.get("pasta") or manifest.get("repo_path")
    pasta = Path(os.path.expanduser(pasta_str)) if pasta_str else None
    repo = varrer_repo(pasta)

    info_s = semideuses.info_semideus(app)
    try:
        saude_s = semideuses.inspecionar_saude_app(app)
    except Exception:
        saude_s = {"status": "ok", "erros_ativos": 0, "achados": []}
    try:
        slos_s = semideuses.slos_semideus(saude_s, semideuses.metricas_controle(app))
    except Exception:
        slos_s = {"nota_slos_pct": 100.0, "slos": []}

    p_snap = snap_procs if snap_procs is not None else snapshot_processos_rapido()
    if "apps" in p_snap:
        proc_apps = {a.get("name"): a for a in (p_snap.get("apps") or []) if isinstance(a, dict)}
        p_app = proc_apps.get(app) or {}
        p_lista = p_app.get("processes") or []
        procs_total = len(procs_cfg) or len(p_lista)
        procs_online = sum(1 for p in p_lista if p.get("running") or p.get("port_open"))
        jobs_map: dict[str, dict] = {}
    else:
        jobs_map = {j["label"]: j for j in (p_snap.get("jobs") or []) if isinstance(j, dict) and j.get("label")}
        procs_total = len(procs_cfg)
        procs_online = 0
        for pc in procs_cfg:
            if not isinstance(pc, dict):
                continue
            p_ab = bool(pc.get("port") and porta_aberta(int(pc["port"])))
            j_ok = bool(pc.get("label") and (jobs_map.get(pc["label"]) or {}).get("pid"))
            if p_ab or j_ok or talos_apps.desligado(pc.get("label")):
                procs_online += 1
    if app == "gateway":
        procs_total = max(1, procs_total)
        procs_online = max(1, procs_online)

    c24, c7d = now - 86400, now - 7 * 86400
    ai_24 = db.one(
        "SELECT COUNT(*) AS tot, "
        "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "SUM(CASE WHEN COALESCE(error,'') LIKE '%timed out%' OR COALESCE(error,'') LIKE '%timeout%' THEN 1 ELSE 0 END) AS to_n "
        "FROM ai_tasks WHERE (app=? OR category=?) AND created_at>=? AND status IN ('completed','failed','error','cancelled')",
        (app, app, c24),
    ) or {}
    ai_7d = db.one(
        "SELECT COUNT(*) AS tot, "
        "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok, "
        "AVG(CASE WHEN duration_s IS NOT NULL THEN duration_s END) AS dur, "
        "AVG(CASE WHEN started_at IS NOT NULL THEN started_at - created_at END) AS esp "
        "FROM ai_tasks WHERE (app=? OR category=?) AND created_at>=? AND status IN ('completed','failed','error','cancelled')",
        (app, app, c7d),
    ) or {}
    presas_ai = int((db.one(
        "SELECT COUNT(*) AS n FROM ai_tasks WHERE (app=? OR category=?) AND status IN ('running','queued') AND created_at < ?",
        (app, app, now - 1200),
    ) or {}).get("n") or 0)

    ai24_tot, ai24_ok, ai24_to = int(ai_24.get("tot") or 0), int(ai_24.get("ok") or 0), int(ai_24.get("to_n") or 0)
    ai7_tot, ai7_ok = int(ai_7d.get("tot") or 0), int(ai_7d.get("ok") or 0)
    modelos_decl = list(ai_cfg.get("models") or [])

    dem_s = snap_demeter
    if dem_s is None:
        try:
            dem_s = demeter.coletar_saude()
        except Exception:
            dem_s = {}
    banco_nome = (MAPA_BANCO_APP.get(app) or (manifest.get("database") or {}).get("name")
                  or f"{app.replace('-', '_')}_db")
    banco_info = next((b for b in (dem_s.get("bancos") or []) if b.get("banco") == banco_nome), None)

    od_rows = db.query("SELECT status, nota_antes, nota_depois FROM odisseu_cards WHERE app=?", (app,))
    od_tot = len(od_rows)
    od_ok = sum(1 for r in od_rows if r.get("status") in ("aprovado", "ajustado"))
    od_del = sum(1 for r in od_rows if r.get("status") == "delegado")
    mil_rows = db.query("SELECT status, nota_odisseu FROM semideuses_milagres WHERE app=?", (app,))
    mil_tot = len(mil_rows)
    mil_od_ok = sum(1 for r in mil_rows if int(r.get("nota_odisseu") or 0) >= 80)
    mil_conc = sum(1 for r in mil_rows if r.get("status") == "concluido")
    mil_fin = sum(1 for r in mil_rows if r.get("status") in ("concluido", "falhou"))
    atlas_ab = int((db.one("SELECT COUNT(*) AS n FROM atlas_ocorrencias WHERE app=? AND status NOT IN ('resolvido','ignorado')", (app,)) or {}).get("n") or 0)

    eg_del = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem='egide' AND app=? AND status IN ('pendente','em_andamento')", (app,)) or {}).get("n") or 0)
    aud_24 = db.one(
        "SELECT COUNT(*) AS tot, "
        "SUM(CASE WHEN status IN ('erro','error','failed') THEN 1 ELSE 0 END) AS err, "
        "SUM(CASE WHEN status='denied' THEN 1 ELSE 0 END) AS den, "
        "AVG(CASE WHEN latency_ms IS NOT NULL AND COALESCE(module,'')!='ai' THEN latency_ms END) AS lat "
        "FROM audit_events WHERE app=? AND ts>=?",
        (app, c24),
    ) or {}
    aud_7d = db.one("SELECT COUNT(*) AS tot, SUM(CASE WHEN status IN ('erro','error','failed') THEN 1 ELSE 0 END) AS err FROM audit_events WHERE app=? AND ts>=?", (app, c7d)) or {}
    aud24_tot, aud24_err, aud24_den = int(aud_24.get("tot") or 0), int(aud_24.get("err") or 0), int(aud_24.get("den") or 0)
    aud7_tot, aud7_err = int(aud_7d.get("tot") or 0), int(aud_7d.get("err") or 0)
    top_err_rec = int((db.one("SELECT MAX(c) AS m FROM (SELECT COUNT(*) AS c FROM audit_events WHERE app=? AND ts>=? AND status IN ('erro','error','failed') GROUP BY action) t", (app, c24)) or {}).get("m") or 0)

    wa_dead = int((db.one("SELECT COUNT(*) AS n FROM wa_outbox WHERE app=? AND status='dead'", (app,)) or {}).get("n") or 0)
    wh_fail = int((db.one("SELECT COUNT(*) AS n FROM webhook_queue WHERE app=? AND status IN ('dead','failed','dropped')", (app,)) or {}).get("n") or 0)
    chat_n = int((db.one("SELECT COUNT(*) AS n FROM semideuses_chat WHERE app=?", (app,)) or {}).get("n") or 0)
    ac_n1 = int((db.one("SELECT COUNT(*) AS n FROM panteao_acoes WHERE app=? AND status IN ('autocura','tratado')", (app,)) or {}).get("n") or 0)
    ac_del = int((db.one("SELECT COUNT(*) AS n FROM panteao_acoes WHERE app=? AND status='delegado'", (app,)) or {}).get("n") or 0)
    del_ab = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE app=? AND status IN ('pendente','em_andamento')", (app,)) or {}).get("n") or 0)
    del_crit = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE app=? AND prioridade='critica' AND status IN ('pendente','em_andamento')", (app,)) or {}).get("n") or 0)
    del_conc = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE app=? AND status='concluida'", (app,)) or {}).get("n") or 0)
    del_tot = del_ab + del_conc

    try:
        pb_semi = playbooks.ler_playbook("semideus") or {}
    except Exception:
        pb_semi = {}
    try:
        arma_semi = prometeu.arma_para_agente("semideus") or {}
    except Exception:
        arma_semi = {}
    try:
        eg_s = egide.coletar_saude() or {}
    except Exception:
        eg_s = {}

    return {
        "now": now, "c24": c24, "c7d": c7d, "app": app,
        "reg": reg, "manifest": manifest, "sdlc_cfg": sdlc_cfg, "ai_cfg": ai_cfg,
        "wa_cfg": wa_cfg, "cat_cfg": cat_cfg, "disk_cfg": disk_cfg, "procs_cfg": procs_cfg,
        "pasta": pasta, "repo": repo, "info_s": info_s, "saude_s": saude_s, "slos_s": slos_s,
        "jobs_map": jobs_map, "procs_total": procs_total, "procs_online": procs_online,
        "ai24_tot": ai24_tot, "ai24_ok": ai24_ok, "ai24_to": ai24_to,
        "ai7_tot": ai7_tot, "ai7_ok": ai7_ok,
        "taxa_ai_24": round(ai24_ok / ai24_tot * 100, 1) if ai24_tot else 100.0,
        "taxa_ai_7": round(ai7_ok / ai7_tot * 100, 1) if ai7_tot else 100.0,
        "taxa_to_24": round(ai24_to / ai24_tot * 100, 1) if ai24_tot else 0.0,
        "dur_ai_7": round(float(ai_7d.get("dur") or 0.0), 1),
        "esp_ai_7": round(float(ai_7d.get("esp") or 0.0), 1),
        "presas_ai": presas_ai,
        "modelos_decl": modelos_decl,
        "tem_heavy": any(ai_queue.is_heavy(m) for m in modelos_decl if isinstance(m, str)),
        "banco_nome": banco_nome, "banco_info": banco_info, "dem_s": dem_s,
        "bkp_global": dem_s.get("backup") or {},
        "bkp_app": (banco_info or {}).get("backup") or {},
        "od_tot": od_tot, "od_ok": od_ok, "od_del": od_del,
        "od_nota_med": round(sum(float(r.get("nota_depois") or r.get("nota_antes") or 0) for r in od_rows) / od_tot, 1) if od_tot else 100.0,
        "od_pct": round(od_ok / od_tot * 100, 1) if od_tot else 100.0,
        "mil_tot": mil_tot, "mil_od_ok": mil_od_ok,
        "mil_od_pct": round(mil_od_ok / mil_tot * 100, 1) if mil_tot else 100.0,
        "esteira_ok_pct": round(mil_conc / mil_fin * 100, 1) if mil_fin else 100.0,
        "atlas_ab": atlas_ab,
        "eg_del": eg_del, "eg_s": eg_s,
        "aud24_tot": aud24_tot, "aud24_den": aud24_den, "aud7_tot": aud7_tot,
        "taxa_aud_24": round(aud24_err / aud24_tot * 100, 1) if aud24_tot else 0.0,
        "taxa_aud_7": round(aud7_err / aud7_tot * 100, 1) if aud7_tot else 0.0,
        "lat_aud_24": round(float(aud_24.get("lat") or 0.0), 1),
        "top_err_rec": top_err_rec,
        "wa_dead": wa_dead, "wh_fail": wh_fail, "chat_n": chat_n,
        "taxa_n1": round(ac_n1 / (ac_n1 + ac_del) * 100, 1) if (ac_n1 + ac_del) else 100.0,
        "del_ab": del_ab, "del_crit": del_crit, "del_conc": del_conc,
        "taxa_n2_app": round(del_conc / del_tot * 100, 1) if del_tot else 100.0,
        "pb_semi": pb_semi, "arma_semi": arma_semi,
        "vig_ok": bool((semideuses._worker is not None and semideuses._worker.is_alive()) or panteao.ativo()),
    }


def fechar_resultado(
    app: str,
    dimensoes_meta: tuple[dict[str, str], ...],
    metricas: list[dict[str, Any]],
    ctx: dict[str, Any],
    *,
    persistir: bool = True,
) -> dict[str, Any]:
    """Valida as exatas 100 métricas (10×10), calcula nível 0–5, alavancas e persiste no PostgreSQL."""
    assert len(dimensoes_meta) == 10, f"Esperado 10 dimensões em {app}, obtido {len(dimensoes_meta)}"
    assert len(metricas) == 100, f"Esperado 100 métricas em {app}, obtido {len(metricas)}"
    assert len({m["id"] for m in metricas}) == 100, f"IDs duplicados em {app}"
    assert len({m["nome"] for m in metricas}) == 100, f"Nomes duplicados em {app}"

    dim_out: list[dict[str, Any]] = []
    for dmeta in dimensoes_meta:
        did = dmeta["id"]
        itens_d = [m for m in metricas if m["dimensao"] == did]
        pts_d = sum(float(m["pontos"]) for m in itens_d)
        ok_d = sum(1 for m in itens_d if m["ok"])
        pct_d = round(pts_d / max(1, len(itens_d)) * 100.0, 1)
        dim_out.append({
            **dmeta,
            "total": len(itens_d),
            "ok": ok_d,
            "warn": sum(1 for m in itens_d if m["status"] == "warn"),
            "bad": sum(1 for m in itens_d if m["status"] == "bad"),
            "nota_pct": pct_d,
            "nivel_float": round(pct_d / 20.0, 2),
        })

    pontos_tot = sum(float(m["pontos"]) for m in metricas)
    metricas_ok = sum(1 for m in metricas if m["ok"])
    nota_pct = round(pontos_tot / 100.0 * 100.0, 1)
    nv = classificar_nivel(nota_pct)

    falhando = [m for m in metricas if not m["ok"]]
    falhando.sort(key=lambda m: (0 if m["status"] == "bad" else 1, m["nivel_exigido"], m["codigo"]))
    alavancas = [
        {
            "codigo": m["codigo"], "dimensao": m["dimensao"], "nome": m["nome"],
            "valor": m["valor"], "meta": m["meta"], "como_subir": m["como_subir"],
        }
        for m in falhando[:8]
    ]

    info_s = ctx["info_s"]
    now = float(ctx["now"])
    resultado: dict[str, Any] = {
        "app": app,
        "semideus": {
            "nome": info_s.get("nome"), "icone": info_s.get("icone"),
            "epiteto": info_s.get("epiteto"), "cor": info_s.get("cor"),
        },
        "nivel": nv,
        "nivel_int": nv["nivel_int"],
        "nivel_float": nv["nivel_float"],
        "nota_pct": nota_pct,
        "metricas_ok": metricas_ok,
        "metricas_warn": sum(1 for m in metricas if m["status"] == "warn"),
        "metricas_bad": sum(1 for m in metricas if m["status"] == "bad"),
        "total_metricas": 100,
        "pior_dimensao": min(dim_out, key=lambda x: x["nota_pct"]),
        "melhor_dimensao": max(dim_out, key=lambda x: x["nota_pct"]),
        "dimensoes": dim_out,
        "alavancas": alavancas,
        "metricas": metricas,
        "calculado_em": now,
    }

    if persistir:
        try:
            db.execute(
                "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, ?, ?, ?)",
                (app, "{}", "sistema" if app in ("gateway", "mac-mini") else "active", now, now),
            )
            db.execute(
                "INSERT OR REPLACE INTO semideus_maturidade("
                "app, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
                "dimensoes_json, metricas_json, alavancas_json, calculado_em) "
                "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    app, nv["nivel_int"], nv["nivel_float"], nota_pct, metricas_ok, 100,
                    json.dumps(dim_out, ensure_ascii=False),
                    json.dumps(metricas, ensure_ascii=False),
                    json.dumps(alavancas, ensure_ascii=False),
                    now,
                ),
            )
            ult_h = db.one("SELECT nota_pct, nivel_int, calculado_em FROM semideus_maturidade_hist WHERE app=? ORDER BY calculado_em DESC LIMIT 1", (app,))
            if (not ult_h) or abs(float(ult_h["nota_pct"]) - nota_pct) >= 0.5 or int(ult_h["nivel_int"]) != nv["nivel_int"] or (now - float(ult_h["calculado_em"])) >= 3600:
                db.execute(
                    "INSERT INTO semideus_maturidade_hist(app, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em) "
                    "VALUES(?, ?, ?, ?, ?, ?)",
                    (app, nv["nivel_int"], nv["nivel_float"], nota_pct, metricas_ok, now),
                )
        except Exception:
            pass
    return resultado
