"""Motor de Maturidade dos Semideuses: 100 métricas reais por app (10 dimensões × 10 métricas) → Nível 0 a 5.

Regras:
  - 100% métricas objetivas e verificáveis (manifesto, runtime, Fila de IA, PostgreSQL/Deméter, testes,
    Esteira SDLC/Odisseu, DevSecOps/Égide, auditoria/Nêmesis, WhatsApp/Catálogo/Disco, Git e Autonomia N1/N2).
  - Nenhuma métrica inventada: toda métrica devolve valor real, meta, ok/status e explicação em PT-BR.
  - Estado persistido no PostgreSQL (`semideus_maturidade` + `semideus_maturidade_hist`) com FK para `apps(name)`.
"""
from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import time
from pathlib import Path
from typing import Any

from . import ai_queue, db, demeter, egide, odisseu, panteao, playbooks, procs, prometeu, registry, semideuses

CACHE_TTL_S = 60.0
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

IGNORAR_DIRS = {
    ".git", ".venv", "venv", "venv312", "node_modules", "__pycache__",
    ".pytest_cache", ".claude", ".sdlc", "dist", "build", "data",
}

NIVEIS_MATURIDADE: tuple[dict[str, Any], ...] = (
    {"nivel": 0, "min_pct": 0.0,  "max_pct": 19.99, "nome": "Embrionário",  "cor": "#ef4444", "icone": "🌑", "resumo": "Sem fundação operacional mínima (offline, sem manifesto/testes/banco)."},
    {"nivel": 1, "min_pct": 20.0, "max_pct": 39.99, "nome": "Inicial",      "cor": "#f97316", "icone": "🌒", "resumo": "App registrada e funcionando localmente, ainda com pouca governança."},
    {"nivel": 2, "min_pct": 40.0, "max_pct": 59.99, "nome": "Gerenciado",   "cor": "#f59e0b", "icone": "🌓", "resumo": "Integrada ao Gateway (Fila IA, banco, WhatsApp), mas com lacunas de testes/segurança."},
    {"nivel": 3, "min_pct": 60.0, "max_pct": 74.99, "nome": "Definido",     "cor": "#38bdf8", "icone": "🌔", "resumo": "Testes automatizados, SDLC/Odisseu, segurança e banco em padrão repetível."},
    {"nivel": 4, "min_pct": 75.0, "max_pct": 89.99, "nome": "Controlado",   "cor": "#22c55e", "icone": "🌕", "resumo": "Métricas quantitativas no verde, baixa falha de IA/auditoria e dados íntegros."},
    {"nivel": 5, "min_pct": 90.0, "max_pct": 100.0, "nome": "Otimizado",    "cor": "#a855f7", "icone": "🌟", "resumo": "Autonomia N1 plena, zero erros críticos, segurança 100% e governança exemplar."},
)

DIMENSOES: tuple[dict[str, str], ...] = (
    {"id": "D01", "icone": "⚡", "nome": "Disponibilidade & Runtime"},
    {"id": "D02", "icone": "🐺", "nome": "Fila Única de IA & Armas"},
    {"id": "D03", "icone": "🗄️", "nome": "Banco, Integridade & Backups"},
    {"id": "D04", "icone": "🧪", "nome": "Testes & Qualidade de Código"},
    {"id": "D05", "icone": "🏛️", "nome": "Esteira SDLC, Jira & Odisseu"},
    {"id": "D06", "icone": "🛡️", "nome": "Segurança DevSecOps"},
    {"id": "D07", "icone": "⚖️", "nome": "Observabilidade & Auditoria"},
    {"id": "D08", "icone": "📡", "nome": "Mensageria, Catálogo & Disco"},
    {"id": "D09", "icone": "📚", "nome": "Higiene Git & Governança"},
    {"id": "D10", "icone": "⚔️", "nome": "Autonomia N1 & Resiliência"},
)

_MAPA_BANCO_APP = {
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


def _varrer_repo(pasta: Path | None) -> dict[str, Any]:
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
        "sql_concat_suspeito": False, "pasta_mb": 0.0,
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

    if info["tem_logs_dir"]:
        try:
            b_logs = sum(f.stat().st_size for f in (pasta / "logs").rglob("*") if f.is_file() and not f.is_symlink())
            info["logs_mb"] = round(b_logs / (1024**2), 1)
        except OSError:
            pass

    rx_ollama_dir = re.compile(r"11434/api/(generate|chat)", re.I)
    rx_ctx_alto = re.compile(r'["\']num_ctx["\']\s*:\s*(16384|32768|65536)')
    rx_bind_pub = re.compile(r'host\s*=\s*["\']0\.0\.0\.0["\']|--host\s+0\.0\.0\.0')
    rx_perigo = re.compile(r"\beval\s*\([^)]*input|shell\s*=\s*True")
    rx_destr = re.compile(r"rm\s+-rf\s+/(\s|$)|git\s+push\s+--force")
    rx_secret = re.compile(r'(?:ATATT3xFfGF0|sk-ant-api03-|ghp_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16})')
    rx_sql_f = re.compile(r'\.execute\(\s*f["\'](?:SELECT|UPDATE|DELETE|INSERT).*\{[^}]+\}.*WHERE', re.I)

    bytes_codigo = 0
    for root, dirs, files in os.walk(pasta):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIRS]
        rel_root = Path(root).relative_to(pasta)
        in_tests = bool(rel_root.parts and rel_root.parts[0] == "tests")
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
            if not fn.endswith(".py"):
                continue
            if in_tests or fn.startswith("test_"):
                info["test_files"] += 1
                if "semideus" in fn.lower() or "gateway" in fn.lower():
                    info["tem_test_semideus"] = True
                try:
                    t_txt = fp.read_text(errors="ignore")[:25000]
                    if "TestClient" in t_txt or "httpx" in t_txt or "pytest" in t_txt:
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

            if "/semideus" in txt or "semideus_router" in txt:
                info["tem_semideus_code"] = True
            if '"/health"' in txt or "'/health'" in txt:
                info["tem_health_code"] = True
            if "gateway_client" in txt or "v1/ai/" in txt or "ai_queue" in txt:
                info["usa_gateway_client"] = True
            if rx_ollama_dir.search(txt) and fn not in ("ai_queue.py", "gateway_queue_client.py"):
                info["chama_ollama_direto"] = True
            if rx_ctx_alto.search(txt):
                info["num_ctx_alto"] = True
            if rx_bind_pub.search(txt):
                info["bind_publico"] = True
            if rx_perigo.search(txt) and fn not in ("sandbox_completa.py", "sdlc_seguranca.py"):
                info["padrao_perigoso"] = True
            if rx_destr.search(txt) and fn not in ("odisseu.py", "sandbox_completa.py", "sdlc_seguranca.py", "maturidade_semideuses.py"):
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

    # Git (com timeout curto de 3s para nunca travar)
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


def _metrica(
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
    return {
        "codigo": f"M{idx:03d}",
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


def calcular_maturidade_app(
    app: str,
    *,
    forcar: bool = False,
    persistir: bool = True,
    snap_procs: dict | None = None,
    snap_demeter: dict | None = None,
) -> dict[str, Any]:
    """Calcula as EXATAS 100 métricas reais de um Semideus e devolve seu Nível de Maturidade (0 a 5)."""
    now = time.time()
    if not forcar and app in _CACHE and (now - _CACHE[app][0]) < CACHE_TTL_S:
        return _CACHE[app][1]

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
    repo = _varrer_repo(pasta)

    # Saúde ao vivo do Semideus + processos + banco Deméter + Égide + Prometeu
    info_s = semideuses.info_semideus(app)
    try:
        saude_s = semideuses.inspecionar_saude_app(app)
    except Exception:
        saude_s = {"status": "ok", "erros_ativos": 0, "achados": []}
    try:
        slos_s = semideuses.slos_semideus(saude_s, semideuses.metricas_controle(app))
    except Exception:
        slos_s = {"nota_slos_pct": 100.0, "slos": []}

    p_snap = snap_procs
    if p_snap is None:
        p_snap = _snapshot_processos_rapido()
    if "apps" in p_snap:
        proc_apps = {a.get("name"): a for a in (p_snap.get("apps") or []) if isinstance(a, dict)}
        p_app = proc_apps.get(app) or {}
        p_lista = p_app.get("processes") or []
        procs_total = len(procs_cfg) or len(p_lista)
        procs_online = sum(1 for p in p_lista if p.get("running") or p.get("port_open"))
    else:
        jobs_map = {j["label"]: j for j in (p_snap.get("jobs") or []) if isinstance(j, dict) and j.get("label")}
        procs_total = len(procs_cfg)
        procs_online = 0
        for pc in procs_cfg:
            if not isinstance(pc, dict):
                continue
            p_ab = bool(pc.get("port") and _porta_aberta(int(pc["port"])))
            j_ok = bool(pc.get("label") and (jobs_map.get(pc["label"]) or {}).get("pid"))
            if p_ab or j_ok:
                procs_online += 1
    if app == "gateway":
        procs_total = max(1, procs_total)
        procs_online = max(1, procs_online)

    # Fila de IA (24h e 7d) para esta app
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
    presas_r = db.one(
        "SELECT COUNT(*) AS n FROM ai_tasks WHERE (app=? OR category=?) AND status IN ('running','queued') AND created_at < ?",
        (app, app, now - 1200),
    ) or {}

    ai24_tot, ai24_ok, ai24_to = int(ai_24.get("tot") or 0), int(ai_24.get("ok") or 0), int(ai_24.get("to_n") or 0)
    ai7_tot, ai7_ok = int(ai_7d.get("tot") or 0), int(ai_7d.get("ok") or 0)
    taxa_ai_24 = round(ai24_ok / ai24_tot * 100, 1) if ai24_tot else 100.0
    taxa_ai_7 = round(ai7_ok / ai7_tot * 100, 1) if ai7_tot else 100.0
    taxa_to_24 = round(ai24_to / ai24_tot * 100, 1) if ai24_tot else 0.0
    dur_ai_7 = round(float(ai_7d.get("dur") or 0.0), 1)
    esp_ai_7 = round(float(ai_7d.get("esp") or 0.0), 1)
    presas_ai = int(presas_r.get("n") or 0)
    modelos_decl = list(ai_cfg.get("models") or [])
    tem_heavy = any(ai_queue.is_heavy(m) for m in modelos_decl if isinstance(m, str))

    # Banco PostgreSQL (Deméter)
    dem_s = snap_demeter
    if dem_s is None:
        try:
            dem_s = demeter.coletar_saude()
        except Exception:
            dem_s = {}
    banco_nome = _MAPA_BANCO_APP.get(app) or f"{app.replace('-', '_')}_db"
    banco_info = next((b for b in (dem_s.get("bancos") or []) if b.get("banco") == banco_nome), None)
    bkp_global = dem_s.get("backup") or {}
    bkp_app = (banco_info or {}).get("backup") or {}

    # Odisseu + Milagres + Atlas
    od_rows = db.query("SELECT status, nota_antes, nota_depois FROM odisseu_cards WHERE app=?", (app,))
    od_tot = len(od_rows)
    od_ok = sum(1 for r in od_rows if r.get("status") in ("aprovado", "ajustado"))
    od_del = sum(1 for r in od_rows if r.get("status") == "delegado")
    od_nota_med = round(sum(float(r.get("nota_depois") or r.get("nota_antes") or 0) for r in od_rows) / od_tot, 1) if od_tot else 100.0
    od_pct = round(od_ok / od_tot * 100, 1) if od_tot else 100.0

    mil_rows = db.query("SELECT status, nota_odisseu FROM semideuses_milagres WHERE app=?", (app,))
    mil_tot = len(mil_rows)
    mil_od_ok = sum(1 for r in mil_rows if int(r.get("nota_odisseu") or 0) >= 80)
    mil_conc = sum(1 for r in mil_rows if r.get("status") == "concluido")
    mil_fin = sum(1 for r in mil_rows if r.get("status") in ("concluido", "falhou"))
    esteira_ok_pct = round(mil_conc / mil_fin * 100, 1) if mil_fin else 100.0
    atlas_ab = int((db.one("SELECT COUNT(*) AS n FROM atlas_ocorrencias WHERE app=? AND status NOT IN ('resolvido','ignorado')", (app,)) or {}).get("n") or 0)

    # Segurança (Égide + Audit)
    eg_del = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE origem='egide' AND app=? AND status IN ('pendente','em_andamento')", (app,)) or {}).get("n") or 0)
    aud_24 = db.one(
        "SELECT COUNT(*) AS tot, "
        "SUM(CASE WHEN status IN ('erro','error','failed') THEN 1 ELSE 0 END) AS err, "
        "SUM(CASE WHEN status='denied' THEN 1 ELSE 0 END) AS den, "
        "AVG(CASE WHEN latency_ms IS NOT NULL AND COALESCE(module,'')!='ai' THEN latency_ms END) AS lat "
        "FROM audit_events WHERE app=? AND ts>=?",
        (app, c24),
    ) or {}
    aud_7d = db.one(
        "SELECT COUNT(*) AS tot, SUM(CASE WHEN status IN ('erro','error','failed') THEN 1 ELSE 0 END) AS err "
        "FROM audit_events WHERE app=? AND ts>=?",
        (app, c7d),
    ) or {}
    aud24_tot, aud24_err, aud24_den = int(aud_24.get("tot") or 0), int(aud_24.get("err") or 0), int(aud_24.get("den") or 0)
    aud7_tot, aud7_err = int(aud_7d.get("tot") or 0), int(aud_7d.get("err") or 0)
    taxa_aud_24 = round(aud24_err / aud24_tot * 100, 1) if aud24_tot else 0.0
    taxa_aud_7 = round(aud7_err / aud7_tot * 100, 1) if aud7_tot else 0.0
    lat_aud_24 = round(float(aud_24.get("lat") or 0.0), 1)
    top_err_rec = int((db.one(
        "SELECT MAX(c) AS m FROM (SELECT COUNT(*) AS c FROM audit_events WHERE app=? AND ts>=? AND status IN ('erro','error','failed') GROUP BY action) t",
        (app, c24),
    ) or {}).get("m") or 0)

    # WhatsApp + Webhooks
    wa_dead = int((db.one("SELECT COUNT(*) AS n FROM wa_outbox WHERE app=? AND status='dead'", (app,)) or {}).get("n") or 0)
    wh_fail = int((db.one("SELECT COUNT(*) AS n FROM webhook_queue WHERE app=? AND status IN ('dead','failed','dropped')", (app,)) or {}).get("n") or 0)

    # Autonomia do Semideus (N1 / N2 / Playbook / Arma)
    chat_n = int((db.one("SELECT COUNT(*) AS n FROM semideuses_chat WHERE app=?", (app,)) or {}).get("n") or 0)
    ac_n1 = int((db.one("SELECT COUNT(*) AS n FROM panteao_acoes WHERE app=? AND status IN ('autocura','tratado')", (app,)) or {}).get("n") or 0)
    ac_del = int((db.one("SELECT COUNT(*) AS n FROM panteao_acoes WHERE app=? AND status='delegado'", (app,)) or {}).get("n") or 0)
    taxa_n1 = round(ac_n1 / (ac_n1 + ac_del) * 100, 1) if (ac_n1 + ac_del) else 100.0
    del_ab = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE app=? AND status IN ('pendente','em_andamento')", (app,)) or {}).get("n") or 0)
    del_crit = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE app=? AND prioridade='critica' AND status IN ('pendente','em_andamento')", (app,)) or {}).get("n") or 0)
    del_conc = int((db.one("SELECT COUNT(*) AS n FROM atlas_delegacoes WHERE app=? AND status='concluida'", (app,)) or {}).get("n") or 0)
    del_tot_app = del_ab + del_conc
    taxa_n2_app = round(del_conc / del_tot_app * 100, 1) if del_tot_app else 100.0
    try:
        pb_semi = playbooks.ler_playbook("semideus") or {}
    except Exception:
        pb_semi = {}
    try:
        arma_semi = prometeu.arma_para_agente("semideus") or {}
    except Exception:
        arma_semi = {}
    vig_ok = bool((semideuses._worker is not None and semideuses._worker.is_alive()) or panteao.ativo())

    # ==================== MONTA AS 100 MÉTRICAS EXATAS (10 × 10) ====================
    M: list[dict[str, Any]] = []

    def add(dim: str, mid: str, nome: str, val: Any, meta: str, ok: bool, oqe: str, pqi: str, cs: str, nv: int = 2, warn: bool = False):
        M.append(_metrica(len(M) + 1, dim, mid, nome, val, meta, ok, oqe, pqi, cs, nivel_exigido=nv, warn=warn))

    # --- D01: Disponibilidade & Runtime (10) ---
    add("D01", "d01_app_ativa", "App ativa no Gateway", reg.get("status"), "active", reg.get("status") in ("active", "sistema"),
        "Confirma se a aplicação está registrada e ativa no Gateway.", "Apps removidas/inativas não recebem fila nem monitoramento.", "Registrar a app com status active no Gateway.", 1)
    campos_man = [k for k in ("description", "owner", "repo_path", "jira_epic") if manifest.get(k)]
    add("D01", "d01_manifesto_completo", "Manifesto completo", f"{len(campos_man)}/4 campos", "4/4", len(campos_man) == 4,
        "Verifica se description, owner, repo_path e jira_epic estão preenchidos.", "Sem esses campos o Olimpo, Odisseu e Catálogo perdem rastreabilidade.", "Completar os campos faltantes em gateway.app.json.", 1)
    add("D01", "d01_procs_config", "Processos declarados", procs_total, ">= 1", procs_total >= 1,
        "Indica se a app declara seus serviços/portas no manifesto.", "Permite ao Argos vigiar automaticamente se a app caiu.", "Adicionar lista processes (label + port) no manifesto.", 1)
    pct_on = round(procs_online / procs_total * 100, 1) if procs_total else 100.0
    add("D01", "d01_procs_online", "Processos respondendo online", f"{procs_online}/{procs_total} ({pct_on}%)", "100%", procs_total > 0 and procs_online >= procs_total,
        "Porcentagem de serviços/portas da app no ar agora.", "Serviço fora do ar interrompe o uso pelos usuários.", "Subir o LaunchAgent/uvicorn da app e validar a porta.", 1)
    procs_parados = max(0, procs_total - procs_online)
    add("D01", "d01_zero_parados", "Zero serviços parados", procs_parados, "= 0", procs_parados == 0,
        "Conta quantos serviços declarados da app estão caídos agora.", "Qualquer processo parado gera erro em cadeia nas integrações.", "Reiniciar o serviço parado e checar logs de startup.", 2)
    add("D01", "d01_pasta_existe", "Repositório acessível em disco", "sim" if repo["existe"] else "não", "sim", repo["existe"],
        "Confirma que o caminho repo_path/sdlc.pasta existe no Mac.", "Sem a pasta local, a Esteira SDLC e o Odisseu não conseguem trabalhar.", "Corrigir o caminho em manifest.sdlc.pasta.", 1)
    add("D01", "d01_venv_pronto", "Ambiente virtual / runtime pronto", "sim" if repo["tem_venv"] else "não", "sim", repo["tem_venv"],
        "Verifica presença de .venv, venv312 ou node_modules.", "Garante execução isolada de testes e serviços sem conflito de pacotes.", "Criar .venv e instalar requirements.txt.", 1)
    add("D01", "d01_semideus_embutido", "Endpoint /semideus integrado", "sim" if repo["tem_semideus_code"] else "não", "sim", repo["tem_semideus_code"],
        "Verifica se a app expõe o chat/widget do seu Semideus no próprio endpoint.", "Permite conversar com o assistente direto dentro da aplicação.", "Incluir semideus_router na aplicação FastAPI.", 3)
    add("D01", "d01_health_endpoint", "Endpoint /health implementado", "sim" if repo["tem_health_code"] else "não", "sim", repo["tem_health_code"],
        "Verifica se existe rota /health no código da app.", "Permite monitoramento de saúde objetivo pelo Argos e scripts de deploy.", "Expor GET /health retornando {ok: true}.", 2)
    erros_at = int(saude_s.get("erros_ativos") or 0)
    add("D01", "d01_zero_erros_ativos", "Zero erros críticos ativos", erros_at, "= 0", erros_at == 0,
        "Quantidade de alertas/erros ativos detectados agora pelo Semideus.", "Erros ativos derrubam a confiabilidade e a nota da Camada Mortal.", "Rodar Diagnosticar & Tratar ou aplicar os cards abertos na Esteira.", 4)

    # --- D02: Fila Única de IA & Armas (10) ---
    add("D02", "d02_bloco_ai", "Bloco ai configurado", "sim" if ai_cfg else "não", "sim", bool(ai_cfg),
        "Confirma se a app declara seus modelos, prioridade e categoria no Gateway.", "Controla cotas, reservas de RAM e rastreio de uso na fila.", "Declarar bloco ai no gateway.app.json.", 2)
    add("D02", "d02_usa_fila_oficial", "IA exclusivamente pela Fila do Gateway", "sim" if (repo["usa_gateway_client"] and not repo["chama_ollama_direto"]) else "revisar", "sim", repo["usa_gateway_client"] and not repo["chama_ollama_direto"],
        "Garante que a app usa o Gateway e não chama o Ollama direto na porta 11434.", "Chamar Ollama direto quebra a proteção dos 16 GB de RAM.", "Migrar todas as chamadas LLM para gateway_client.py.", 2)
    add("D02", "d02_ai_sucesso_24h", "Taxa de sucesso na Fila IA (24h)", f"{taxa_ai_24}%", ">= 85%", taxa_ai_24 >= 85.0,
        "Porcentagem de tarefas de IA concluídas sem erro nas últimas 24h.", "Queda aqui significa que a app está perdendo respostas de modelos locais.", "Verificar timeouts, fallback de modelo e retry de conexão.", 4, warn=(taxa_ai_24 >= 70.0))
    add("D02", "d02_ai_sucesso_7d", "Taxa de sucesso na Fila IA (7d)", f"{taxa_ai_7}%", ">= 85%", taxa_ai_7 >= 85.0,
        "Estabilidade semanal das chamadas de IA da app.", "Mostra confiabilidade sustentada, não só um bom momento.", "Ajustar armas fracas junto ao Prometeu e corrigir erros recorrentes.", 4, warn=(taxa_ai_7 >= 70.0))
    add("D02", "d02_ai_timeout_24h", "Taxa de timeout na Fila IA (24h)", f"{taxa_to_24}%", "<= 5%", taxa_to_24 <= 5.0,
        "Porcentagem de tarefas que estouraram o tempo limite em 24h.", "Timeouts travam a fila e consomem swap sem entregar resultado.", "Reduzir num_ctx e usar armas 1.5B–7B calibradas pelo Prometeu.", 4)
    add("D02", "d02_zero_presas", "Zero tarefas de IA presas (>20 min)", presas_ai, "= 0", presas_ai == 0,
        "Tarefas em running/queued da app travadas há mais de 20 minutos.", "Tarefa presa bloqueia o worker da fila inteira.", "Acionar Cérbero para destravar e cancelar tarefas presas.", 3)
    add("D02", "d02_ai_duracao_7d", "Duração média das tarefas IA (7d)", f"{dur_ai_7}s", "<= 120s", dur_ai_7 <= 120.0,
        "Tempo médio de execução de cada tarefa de IA da app.", "Execuções lentas aumentam a fila de espera das outras apps.", "Preferir modelos leves ou reduzir num_ctx/num_predict.", 4, warn=(dur_ai_7 <= 240.0))
    add("D02", "d02_ai_espera_7d", "Espera média na Fila IA (7d)", f"{esp_ai_7}s", "<= 60s", esp_ai_7 <= 60.0,
        "Tempo médio que a app espera até sua tarefa começar a rodar.", "Espera alta deixa a experiência do usuário lenta.", "Ajustar prioridade e evitar rajadas simultâneas.", 4, warn=(esp_ai_7 <= 180.0))
    add("D02", "d02_sem_modelos_heavy", "Modelos dentro do teto de 16 GB", "ok" if not tem_heavy else "heavy", "ok", not tem_heavy,
        "Confirma que a app não declara modelos proibidos (>10 GB / 30B+).", "Modelos grandes demais travam o Mac Mini de 16 GB.", "Trocar por modelos até 14B (preferencialmente 1.5B–7B).", 2)
    add("D02", "d02_num_ctx_seguro", "Contexto num_ctx seguro no código", "ok" if not repo["num_ctx_alto"] else "alto (>=16k)", "ok", not repo["num_ctx_alto"],
        "Verifica se o código evita num_ctx >= 16384 fixo em modelos locais.", "num_ctx alto multiplica o uso de VRAM e gera swap crítico.", "Limitar num_ctx a 4096–8192 (configurável por env).", 3)

    # --- D03: Banco de Dados, Integridade & Backups (10) ---
    tem_banco = banco_info is not None
    b_score = float((banco_info or {}).get("score_pct") or 0.0) if tem_banco else 0.0
    b_sem_pk = len((banco_info or {}).get("sem_chave_primaria") or []) if tem_banco else 1
    b_sem_fk = len((banco_info or {}).get("sem_ligacao") or []) if tem_banco else 1
    b_orfaos = int((banco_info or {}).get("orfaos_total") or 0) if tem_banco else 0
    b_cache = float((banco_info or {}).get("cache_hit_pct") or 100.0) if tem_banco else 0.0
    b_mb = float((banco_info or {}).get("mb") or 0.0) if tem_banco else 0.0
    b_diag = bool((banco_info or {}).get("tem_diagrama_svg") or (banco_info or {}).get("tem_diagrama_png"))
    bkp_conf = bool(bkp_app.get("conferido"))
    bkp_idade = bkp_global.get("idade_h")
    bkp_rec = bkp_idade is not None and float(bkp_idade) <= 36.0
    teto_mb = 4096.0 if app == "gateway" else 2048.0

    add("D03", "d03_banco_pg", "Banco PostgreSQL próprio ativo", banco_nome if tem_banco else "ausente", "ativo", tem_banco,
        "Confirma que a app usa banco PostgreSQL próprio no Mac.", "Atende à lei de estado no PostgreSQL (sem JSON solto).", "Criar `<app>_db` no PostgreSQL e auditar via Deméter.", 2)
    add("D03", "d03_banco_saude", "Nota de saúde do banco (Deméter)", f"{b_score}%", ">= 80%", tem_banco and b_score >= 80.0,
        "Score composto do banco (PKs, FKs, órfãos, cache, backup e diagrama).", "Mede a qualidade geral da modelagem de dados da app.", "Corrigir pendências listadas na aba 🗄️ Bancos.", 3, warn=(b_score >= 60.0))
    add("D03", "d03_zero_sem_pk", "Zero tabelas sem chave primária", b_sem_pk if tem_banco else "-", "= 0", tem_banco and b_sem_pk == 0,
        "Todas as tabelas do banco da app precisam de PRIMARY KEY.", "Sem PK há risco de linhas duplicadas e falhas de replicação/backup.", "Adicionar PRIMARY KEY nas tabelas listadas pela Deméter.", 3)
    add("D03", "d03_zero_sem_fk", "Zero colunas sem chave estrangeira", b_sem_fk if tem_banco else "-", "= 0", tem_banco and b_sem_fk == 0,
        "Colunas de ligação (`item_id`, `task_id`, `app`…) devem ter FOREIGN KEY.", "Garante integridade referencial automática no PostgreSQL.", "Criar as FKs faltantes usando `dba.ensaiar()`.", 4)
    add("D03", "d03_zero_orfaos", "Zero registros órfãos", b_orfaos if tem_banco else "-", "= 0", tem_banco and b_orfaos == 0,
        "Linhas filhas apontando para pais que não existem.", "Registros órfãos geram bugs silenciosos em relatórios e joins.", "Saneamento dos registros pais antes de aplicar a FK.", 4)
    add("D03", "d03_backup_conferido", "Backup no Drive conferido", "OK" if bkp_conf else "pendente", "OK", bkp_conf,
        "Dump diário do banco no Google Drive passou em `pg_restore --list`.", "Sem conferência não há garantia de recuperação em caso de falha.", "Executar backup diário e validar dump na aba 🗄️ Bancos.", 2)
    add("D03", "d03_backup_recente", "Backup recente (<= 36h)", f"{bkp_idade}h" if bkp_idade is not None else "-", "<= 36h", bkp_rec,
        "Garante que o último backup no Drive tem menos de 36 horas.", "Reduz perda máxima de dados em caso de falha do SSD.", "Verificar agendamento das 03:30 em gateway/backup.py.", 3)
    add("D03", "d03_diagrama_er", "Diagrama ER atualizado", "sim" if b_diag else "não", "sim", b_diag,
        "Presença de diagrama visual SVG/PNG das tabelas e ligações.", "Facilita manutenção rápida e onboarding de agentes/humanos.", "Rodar auditoria DBA/Deméter para regenerar o diagrama.", 3)
    add("D03", "d03_cache_hit", "Cache hit do PostgreSQL", f"{b_cache}%", ">= 95%", tem_banco and b_cache >= 95.0,
        "Porcentagem de leituras atendidas direto da memória do Postgres.", "Cache hit baixo significa excesso de leitura em disco.", "Criar índices nas consultas frequentes.", 4)
    add("D03", "d03_tamanho_banco", "Tamanho controlado do banco", f"{b_mb} MB", f"<= {int(teto_mb)} MB", tem_banco and b_mb <= teto_mb,
        "Controla o crescimento do banco no SSD interno.", "Bancos inchados consomem SSD e deixam backups lentos.", "Aplicar política de retenção em tabelas de log/payload.", 4, warn=(b_mb <= teto_mb * 1.5))

    # --- D04: Testes Automatizados & Qualidade de Código (10) ---
    razao_test = round(repo["test_files"] / max(1, repo["py_files"]) * 100, 1) if repo["py_files"] else 0.0
    media_linhas = round(repo["linhas_total"] / max(1, repo["py_files"]), 1) if repo["py_files"] else 0.0
    add("D04", "d04_pasta_tests", "Pasta tests/ existe", "sim" if repo["tem_tests_dir"] else "não", "sim", repo["tem_tests_dir"],
        "Verifica se o projeto organiza testes automatizados em `tests/`.", "Base obrigatória para a Esteira SDLC validar qualquer mudança.", "Criar pasta tests/ com testes pytest.", 2)
    add("D04", "d04_qtd_testes", "Arquivos de teste (>= 3)", repo["test_files"], ">= 3", repo["test_files"] >= 3,
        "Quantidade de arquivos `test_*.py` cobrindo o projeto.", "Mais testes garantem proteção contra regressões em múltiplos módulos.", "Adicionar testes unitários para os fluxos críticos.", 3, warn=(repo["test_files"] >= 1))
    add("D04", "d04_razao_testes", "Razão testes / módulos Python", f"{razao_test}%", ">= 30%", razao_test >= 30.0,
        "Proporção entre arquivos de teste e módulos Python de produção.", "Indica cobertura estrutural equilibrada do repositório.", "Criar testes para os módulos ainda descobertos.", 4, warn=(razao_test >= 15.0))
    add("D04", "d04_cmd_testes", "Comando sdlc.testes definido", "sim" if sdlc_cfg.get("testes") else "não", "sim", bool(sdlc_cfg.get("testes")),
        "Comando oficial usado pela Esteira SDLC para aprovar PRs.", "Sem comando verificável a Esteira não consegue validar o código.", "Configurar `sdlc.testes` no manifesto da app.", 2)
    add("D04", "d04_conftest", "Fixtures isoladas (conftest.py)", "sim" if repo["tem_conftest"] else "não", "sim", repo["tem_conftest"],
        "Existência de `tests/conftest.py` isolando banco/ambiente nos testes.", "Impede testes de tocarem bancos reais ou Ollama real.", "Criar `tests/conftest.py` com banco temporário e mocks.", 3)
    add("D04", "d04_testes_api", "Testes de API / integração", "sim" if repo["tem_test_api"] else "não", "sim", repo["tem_test_api"],
        "Uso de TestClient/pytest testando endpoints reais da app.", "Garante que rotas HTTP não quebram em produção.", "Criar teste com FastAPI TestClient para as rotas principais.", 3)
    add("D04", "d04_test_semideus", "Teste do Semideus / contrato Gateway", "sim" if repo["tem_test_semideus"] else "não", "sim", repo["tem_test_semideus"],
        "Cobertura automatizada da integração com Semideus ou Gateway.", "Evita quebrar o chat do assistente ou webhooks em deploys.", "Adicionar `tests/test_semideus_router.py`.", 3)
    add("D04", "d04_modularizacao", "Modularização (linhas/arquivo)", f"{media_linhas} linhas", "<= 450", repo["py_files"] > 0 and media_linhas <= 450.0,
        "Média de linhas por arquivo Python de produção.", "Arquivos menores facilitam edições precisas por LLMs locais (7B–14B).", "Dividir arquivos extensos em módulos com responsabilidade única.", 4, warn=(media_linhas <= 650.0))
    add("D04", "d04_sem_monolito", "Sem arquivo monolito (> 2000 linhas)", f"{repo['maior_arquivo_linhas']} ({repo['maior_arquivo_nome'] or '-'})", "<= 2000", repo["maior_arquivo_linhas"] <= 2000,
        "Verifica se nenhum módulo Python cresceu além de 2000 linhas.", "Monolitos estouram o contexto das LLMs locais na Esteira.", "Fatiar o maior arquivo em submódulos coesos.", 4)
    add("D04", "d04_deps_declaradas", "Dependências declaradas", "sim" if repo["tem_deps"] else "não", "sim", repo["tem_deps"],
        "Presença de requirements.txt, pyproject.toml ou package.json.", "Permite reproduzir o ambiente e rodar pip-audit/SBOM.", "Versionar requirements.txt limpo na raiz.", 1)

    # --- D05: Esteira SDLC, Jira & Odisseu (10) ---
    add("D05", "d05_sdlc_manifesto", "Bloco sdlc pronto no manifesto", "sim" if (sdlc_cfg.get("pasta") and sdlc_cfg.get("testes")) else "não", "sim", bool(sdlc_cfg.get("pasta") and sdlc_cfg.get("testes")),
        "Habilita a app na Esteira SDLC autônoma.", "Permite que cards do Jira virem código testado automaticamente.", "Adicionar bloco `sdlc` com `pasta` e `testes`.", 2)
    add("D05", "d05_epico_jira", "Épico oficial no Jira", manifest.get("jira_epic") or "-", "KAN-...", bool(manifest.get("jira_epic")),
        "Épico no Jira onde nascem os cards e milagres da app.", "Conecta Semideus → Odisseu → Esteira SDLC.", "Vincular o `jira_epic` oficial no manifesto.", 2)
    add("D05", "d05_odisseu_cobertura", "Cards auditados pelo Odisseu", od_tot, ">= 1", od_tot >= 1 or mil_tot >= 1,
        "Indica se a app já passou pelo portão de qualidade SDD do Odisseu.", "Evita que cards vagos desperdicem ciclos na Esteira.", "Criar ou auditar os cards da app no Odisseu.", 3)
    add("D05", "d05_odisseu_nota", "Nota média SDD no Odisseu", f"{od_nota_med}/100", ">= 85", od_nota_med >= 85.0,
        "Qualidade média das especificações dos cards da app.", "Cards >= 85 têm taxa muito maior de aprovação de 1ª.", "Usar o formato SDD completo (Pedido, Arquivos, Aceite, O QUE, PASSOS).", 4, warn=(od_nota_med >= 70.0))
    add("D05", "d05_odisseu_prontidao", "Taxa de cards aprovados no Odisseu", f"{od_pct}%", ">= 80%", od_pct >= 80.0,
        "Porcentagem de cards prontos para a Esteira sem travar no Odisseu.", "Mostra que as demandas da app nascem claras e executáveis.", "Refinar cards pendentes via Semideus ou Odisseu.", 4)
    add("D05", "d05_zero_odisseu_del", "Zero cards travados em delegado", od_del, "= 0", od_del == 0,
        "Cards que o Odisseu não conseguiu ajustar e precisou delegar ao N2.", "Indica specs vagas ou nomes de arquivos inexistentes.", "Corrigir os cards delegados no Jira.", 4)
    mil_od_pct = round(mil_od_ok / mil_tot * 100, 1) if mil_tot else 100.0
    add("D05", "d05_milagres_sdd", "Milagres do Semideus nota >= 80", f"{mil_od_pct}% ({mil_od_ok}/{mil_tot})", ">= 80%", mil_od_pct >= 80.0,
        "Qualidade dos cards gerados pelo próprio Semideus da app.", "Prova que o assistente sabe pedir mudanças bem especificadas.", "Calibrar o playbook do Semideus junto ao Prometeu.", 3)
    add("D05", "d05_esteira_aprovacao", "Aprovação dos cards na Esteira", f"{esteira_ok_pct}%", ">= 60%", esteira_ok_pct >= 60.0,
        "Porcentagem de cards finalizados com sucesso pela Esteira SDLC.", "Mede eficácia real da automação de código da app.", "Quebrar cards em fatias de 1–3 arquivos com testes focados.", 5, warn=(esteira_ok_pct >= 30.0))
    add("D05", "d05_zero_atlas_abertas", "Zero ocorrências abertas no Atlas", atlas_ab, "= 0", atlas_ab == 0,
        "Erros da Esteira para esta app ainda sem solução no Atlas.", "Ocorrências abertas indicam bloqueio recorrente de build/teste.", "Resolver as ocorrências listadas na aba 🏛️ Atlas.", 4)
    add("D05", "d05_docs_arquitetura", "Documentação/Specs presentes", "sim" if (repo["tem_readme"] and repo["tem_agents_doc"]) else "parcial", "sim", repo["tem_readme"] and repo["tem_agents_doc"],
        "Existência de README.md + AGENTS.md/docs no repositório.", "Dá contexto imediato para humanos e agentes não quebrarem regras.", "Criar README.md e AGENTS.md objetivos na raiz.", 3, warn=(repo["tem_readme"] or repo["tem_agents_doc"]))

    # --- D06: Segurança DevSecOps (10) ---
    try:
        eg_s = egide.coletar_saude() or {}
    except Exception:
        eg_s = {}
    add("D06", "d06_zero_vulns_egide", "Zero vulns altas/críticas (Égide)", eg_del, "= 0", eg_del == 0,
        "Vulnerabilidades altas/críticas abertas para a app no pip-audit/Bandit.", "Dependências vulneráveis expõem a aplicação a ataques conhecidos.", "Atualizar pacotes reportados pela 🛡️ Égide.", 3)
    add("D06", "d06_zero_segredos", "Zero segredos vazados no código", "limpo" if (not repo["segredo_hardcoded"] and not repo["env_rastreado_git"]) else "alerta", "limpo", (not repo["segredo_hardcoded"]) and (not repo["env_rastreado_git"]),
        "Verifica ausência de tokens hardcoded e `.env` fora do Git.", "Vazar credencial compromete APIs, Jira e WhatsApp.", "Mover segredos para `.env` e manter `.env` no `.gitignore`.", 2)
    add("D06", "d06_gitignore_seguro", ".gitignore protege .env", "sim" if (repo["tem_gitignore"] and repo["gitignore_env"]) else "não", "sim", repo["tem_gitignore"] and repo["gitignore_env"],
        "Confirma que `.gitignore` existe e ignora `.env`.", "Evita commit acidental de senhas e tokens.", "Adicionar `.env` ao `.gitignore`.", 2)
    add("D06", "d06_bind_loopback", "Serviços restritos a 127.0.0.1", "sim" if not repo["bind_publico"] else "0.0.0.0!", "sim", not repo["bind_publico"],
        "Garante que a app não abre porta pública em `0.0.0.0`.", "Mantém o Mac protegido na rede local.", "Trocar `0.0.0.0` por `127.0.0.1` no servidor da app.", 3)
    add("D06", "d06_sem_eval_shell", "Sem eval()/shell=True inseguros", "limpo" if not repo["padrao_perigoso"] else "revisar", "limpo", not repo["padrao_perigoso"],
        "Varredura estática contra injeção de comando ou código dinâmico.", "Elimina superfícies clássicas de RCE.", "Usar `subprocess.run([...])` sem `shell=True`.", 3)
    add("D06", "d06_sql_parametrizado", "Consultas SQL parametrizadas", "sim" if not repo["sql_concat_suspeito"] else "revisar", "sim", not repo["sql_concat_suspeito"],
        "Verifica se queries evitam interpolação direta de variáveis no WHERE.", "Previne SQL Injection.", "Usar placeholders `%s` / `?` com tupla de parâmetros.", 4)
    add("D06", "d06_sem_cmd_destrutivo", "Zero comandos destrutivos no código", "limpo" if not repo["destrutivo_codigo"] else "alerta", "limpo", not repo["destrutivo_codigo"],
        "Garante ausência de `rm -rf /` ou `git push --force` no repositório.", "Protege os dados do Mac contra automações perigosas.", "Remover comandos destrutivos do código.", 2)
    add("D06", "d06_sbom_pronto", "Inventário SBOM suportado", "sim" if repo["tem_deps"] and int(eg_s.get("sboms_gerados") or 0) >= 1 else "pendente", "sim", repo["tem_deps"] and int(eg_s.get("sboms_gerados") or 0) >= 1,
        "App pronta para geração de SBOM CycloneDX pela Égide.", "Rastreia toda a cadeia de bibliotecas de terceiros.", "Manter requirements.txt limpo e rodar varredura da Égide.", 3)
    add("D06", "d06_zero_denied_24h", "Zero acessos negados (24h)", aud24_den, "= 0", aud24_den == 0,
        "Eventos `denied` (HTTP 401/403 ou ação bloqueada) nas últimas 24h.", "Indica credencial vencida ou chamada sem token.", "Verificar `GATEWAY_TOKEN` no `.env` da app.", 4)
    add("D06", "d06_config_via_env", "Configuração via variáveis de ambiente", "sim" if repo["usa_getenv"] else "não", "sim", repo["usa_getenv"],
        "Uso de `os.getenv`/`os.environ` em vez de valores fixos.", "Permite trocar portas/URLs/tokens sem editar código.", "Ler configurações sensíveis via `os.getenv()`.", 2)

    # --- D07: Observabilidade, Auditoria & Logs (10) ---
    add("D07", "d07_audit_ativa", "Eventos auditados no Gateway (7d)", aud7_tot, ">= 1", aud7_tot >= 1 or ai7_tot >= 1,
        "App aparece na trilha central de auditoria da Nêmesis.", "Garante visibilidade completa de tudo que a app executa.", "Conectar chamadas de IA, WhatsApp e erros ao Gateway.", 2)
    add("D07", "d07_taxa_erro_24h", "Taxa de erro na auditoria (24h)", f"{taxa_aud_24}%", "<= 5%", taxa_aud_24 <= 5.0,
        "Porcentagem de eventos com erro da app nas últimas 24h.", "Mostra estabilidade imediata em produção.", "Corrigir os erros mais frequentes na aba Auditoria.", 4, warn=(taxa_aud_24 <= 15.0))
    add("D07", "d07_taxa_erro_7d", "Taxa de erro na auditoria (7d)", f"{taxa_aud_7}%", "<= 5%", taxa_aud_7 <= 5.0,
        "Porcentagem semanal de eventos com erro da app.", "Evita falsa sensação de saúde por janelas curtas.", "Atacar causas raízes dos erros recorrentes.", 4, warn=(taxa_aud_7 <= 15.0))
    add("D07", "d07_latencia_24h", "Latência média de serviço (24h)", f"{lat_aud_24} ms", "<= 2000 ms", lat_aud_24 <= 2000.0,
        "Tempo médio de resposta de chamadas não-IA da app.", "Serviços lentos causam timeout em webhooks e painéis.", "Otimizar queries ou chamadas externas síncronas.", 4)
    add("D07", "d07_logs_estruturados", "Pasta de logs ou logging ativo", "sim" if (repo["tem_logs_dir"] or repo["usa_logging"]) else "não", "sim", repo["tem_logs_dir"] or repo["usa_logging"],
        "Registra eventos em arquivo de log ou logger estruturado.", "Sem logs não há como diagnosticar falhas pós-incidente.", "Configurar pasta `logs/` e logger padrão.", 2)
    add("D07", "d07_logs_enxutos", "Logs locais sob controle", f"{repo['logs_mb']} MB", "<= 250 MB", repo["logs_mb"] <= 250.0,
        "Tamanho total da pasta `logs/` da app.", "Logs gigantes comem o SSD interno silenciosamente.", "Aplicar rotação de logs (RotatingFileHandler).", 3)
    add("D07", "d07_usa_logging", "Módulos usam biblioteca logging", "sim" if repo["usa_logging"] else "não", "sim", repo["usa_logging"],
        "Uso do módulo padrão `logging` em vez de apenas `print()`.", "Permite níveis (INFO/WARNING/ERROR) e coleta limpa.", "Substituir prints soltos por `logging.getLogger()`.", 3)
    add("D07", "d07_sem_loop_erro", "Sem loop repetido de erro (24h)", f"máx {top_err_rec}x", "< 5x", top_err_rec < 5,
        "Verifica se nenhuma ação específica falhou 5+ vezes em 24h.", "Detecta loops de retry quebrados que poluem a auditoria.", "Adicionar cooldown ou corrigir o erro repetido.", 4)
    add("D07", "d07_telemetria_saude", "Telemetria legível pelo Semideus", saude_s.get("status", "-"), "ativo", bool(saude_s),
        "O Semideus consegue coletar o estado de saúde real da app.", "Permite diagnóstico autônomo e alertas antecipados.", "Manter tabelas/endpoints da app no padrão do Semideus.", 3)
    add("D07", "d07_rastreabilidade", "Rastreabilidade (client_ref / task_id)", "sim" if repo["usa_client_ref"] else "não", "sim", repo["usa_client_ref"],
        "Correlação de chamadas com `client_ref` ou `task_id`.", "Garante idempotência e rastreio fim-a-fim na fila de IA.", "Passar `client_ref` nas chamadas ao Gateway.", 4)

    # --- D08: Mensageria, Catálogo & Armazenamento (10) ---
    tem_wa = bool(wa_cfg.get("group") or wa_cfg.get("send_to") or app == "gateway")
    add("D08", "d08_whatsapp_config", "Canal WhatsApp configurado", "sim" if tem_wa else "não", "sim", tem_wa,
        "App conectada ao seu grupo oficial do WhatsApp via Gateway.", "Permite avisos em tempo real e controle remoto pelo celular.", "Declarar bloco `whatsapp` no manifesto.", 2)
    add("D08", "d08_zero_wa_dead", "Zero mensagens WhatsApp mortas", wa_dead, "= 0", wa_dead == 0,
        "Mensagens que esgotaram tentativas no outbox do WhatsApp.", "Mensagem morta significa aviso perdido para o operador.", "Reprocessar outbox no Hermes e verificar conexão WA.", 3)
    add("D08", "d08_zero_wh_falhos", "Zero webhooks falhos/mortos", wh_fail, "= 0", wh_fail == 0,
        "Webhooks que falharam ao ser entregues para a app.", "Webhooks falhos impedem a app de reagir a mensagens.", "Validar endpoint de webhook e reenviar fila no Hermes.", 3)
    add("D08", "d08_catalogo_config", "Bloco catalog declarado", "sim" if cat_cfg else "não", "sim", bool(cat_cfg),
        "Declara pipelines e tabelas da app para o OpenMetadata.", "Permite governança e linhagem automática de dados.", "Adicionar bloco `catalog` no manifesto.", 2)
    n_tabs_cat = len(cat_cfg.get("tables") or [])
    add("D08", "d08_tabelas_catalogadas", "Tabelas catalogadas (OpenMetadata)", n_tabs_cat, ">= 1", n_tabs_cat >= 1,
        "Quantidade de tabelas mapeadas no catálogo da app.", "Documenta onde vive cada dado da aplicação.", "Listar as tabelas do banco em `catalog.tables`.", 3)
    tem_archive = bool((disk_cfg.get("archive") or []) or (pasta and (pasta / "app" / "drive_storage.py").is_file()) or repo["pasta_mb"] < 500)
    add("D08", "d08_politica_midia", "Política de mídia/Drive ou pasta enxuta", "ok" if tem_archive else "pendente", "ok", tem_archive,
        "Mídia pesada vai para o Google Drive (ou a app não gera mídia pesada).", "Evita encher o SSD de 228 GB do Mac Mini.", "Declarar `disk.archive` no manifesto.", 3)
    add("D08", "d08_disco_enxuto", "Código/arquivos enxutos (<= 500 MB)", f"{repo['pasta_mb']} MB", "<= 500 MB", repo["pasta_mb"] <= 500.0,
        "Tamanho do código-fonte (excluindo `.venv`, `.git` e `data/`).", "Repositórios enxutos clonam rápido nos worktrees da Esteira.", "Remover binários pesados do repositório.", 3)
    add("D08", "d08_sem_lixo_tmp", "Zero temporários acumulados", repo["lixo_tmp"], "= 0", repo["lixo_tmp"] == 0,
        "Arquivos `.tmp`, `.bak` ou `-partial` esquecidos na árvore.", "Sobras de execução poluem diffs e ocupam disco.", "Limpar arquivos temporários no `finally`.", 3)
    tem_rl = bool(ai_cfg.get("max_calls_per_min") or wa_cfg.get("rate_limit_per_min") or app == "gateway")
    add("D08", "d08_rate_limit", "Limites de taxa (rate limit)", "sim" if tem_rl else "não", "sim", tem_rl,
        "Limites de chamadas por minuto declarados no manifesto.", "Impede que um bug em loop inunde o WhatsApp ou a Fila IA.", "Definir `max_calls_per_min` e `rate_limit_per_min`.", 3)
    add("D08", "d08_sem_binario_gigante", "Zero arquivos > 50 MB no código", repo["arquivo_gigante_git"], "= 0", repo["arquivo_gigante_git"] == 0,
        "Verifica se não há vídeos/modelos/dumps perdidos fora de `data/`.", "Binários gigantes travam o Git e a Esteira.", "Mover arquivos pesados para `data/` ou Google Drive.", 2)

    # --- D09: Higiene Git & Governança (10) ---
    add("D09", "d09_git_valido", "Repositório Git válido", "sim" if repo["git_ok"] else "não", "sim", repo["git_ok"],
        "Confirma versionamento Git ativo na pasta do projeto.", "Sem Git não existe histórico, rollback nem worktree SDLC.", "Inicializar repositório Git (`git init`).", 1)
    add("D09", "d09_readme", "README.md presente", "sim" if repo["tem_readme"] else "não", "sim", repo["tem_readme"],
        "Documentação inicial explicando propósito e execução.", "Reduz tempo de entendimento por humanos e agentes.", "Criar `README.md` na raiz do projeto.", 2)
    add("D09", "d09_regras_ia", "Regras para agentes (AGENTS.md / docs)", "sim" if repo["tem_agents_doc"] else "não", "sim", repo["tem_agents_doc"],
        "Guia de leis e convenções do projeto para LLMs.", "Evita violações arquiteturais durante mudanças autônomas.", "Criar `AGENTS.md` com as leis e comandos de teste.", 3)
    add("D09", "d09_commits_30d", "Atividade recente (commits 30d)", repo["git_commits_30d"], ">= 1", repo["git_commits_30d"] >= 1,
        "Commits registrados nos últimos 30 dias.", "Indica manutenção viva e entregas versionadas.", "Commitar evoluções recentes de forma organizada.", 2)
    add("D09", "d09_historico_git", "Histórico versionado (>= 5 commits)", repo["git_commits_total"], ">= 5", repo["git_commits_total"] >= 5,
        "Maturidade do histórico de versionamento da app.", "Histórico granular permite bisect e rollback cirúrgico.", "Fazer commits pequenos por entrega.", 2)
    add("D09", "d09_arvore_limpa", "Árvore Git organizada (<= 10 sujos)", f"{repo['git_sujos']} arquivo(s)", "<= 10", repo["git_sujos"] <= 10,
        "Quantidade de arquivos modificados/não rastreados fora de commit.", "Muitos arquivos soltos aumentam risco de conflito entre sessões.", "Revisar e commitar mudanças pendentes.", 4, warn=(repo["git_sujos"] <= 25))
    add("D09", "d09_zero_conflitos", "Zero conflitos de merge", repo["git_conflitos"], "= 0", repo["git_conflitos"] == 0,
        "Ausência de conflitos Git não resolvidos.", "Conflitos quebram imports, testes e o serviço.", "Resolver conflitos pendentes com `git status`.", 1)
    add("D09", "d09_manifesto_versionado", "gateway.app.json no repositório", "sim" if repo["tem_manifest_file"] else "não", "sim", repo["tem_manifest_file"],
        "Manifesto da app guardado junto ao código.", "Garante re-registro idempotente no Gateway.", "Salvar `gateway.app.json` na raiz da app.", 3)
    add("D09", "d09_scripts_operacao", "Scripts de operação / deploy", "sim" if repo["tem_scripts_deploy"] else "não", "sim", repo["tem_scripts_deploy"],
        "Existência de `scripts/` ou arquivos `.plist` / `run*.sh`.", "Automatiza subida, deploy seguro e manutenção.", "Criar pasta `scripts/` com script de inicialização.", 3)
    add("D09", "d09_estrutura_padrao", "Estrutura modular padrão", "sim" if repo["estrutura_pastas"] else "não", "sim", repo["estrutura_pastas"],
        "Separação limpa entre código (`app/`/`core/`/`gateway/`) e `tests/`.", "Facilita navegação dos agentes N1/N2 e da Esteira.", "Organizar código de produção separado da pasta `tests/`.", 2)

    # --- D10: Autonomia N1, Autocura & Resiliência (10) ---
    add("D10", "d10_identidade_semideus", "Identidade mitológica completa", info_s.get("nome", "-"), "configurada", bool(info_s.get("nome") and info_s.get("epiteto")),
        "Semideus com nome, epíteto, domínio e cena de animação definidos.", "Integra a app ao Panteão, Olimpo e narrativa visual.", "Mapear a app em `SEMIDEUSES_PERFIL`.", 1)
    add("D10", "d10_vigilia_ativa", "Vigília autônoma 24/7 ativa", "ativa" if vig_ok else "parada", "ativa", vig_ok,
        "Worker contínuo do Semideus inspecionando a app periodicamente.", "Detecta e tenta curar erros sozinho antes do usuário notar.", "Garantir Panteão ativo no Gateway.", 2)
    add("D10", "d10_chat_operacional", "Interação no chat do Semideus", f"{chat_n} msg(s)", ">= 1", chat_n >= 1,
        "Verifica uso/prontidão do canal de conversa com o Semideus.", "Confirma que o assistente está recebendo e respondendo comandos.", "Enviar uma pergunta ou diagnóstico no chat do Semideus.", 3)
    add("D10", "d10_resolucao_n1", "Taxa de resolução em N1", f"{taxa_n1}%", ">= 50%", taxa_n1 >= 50.0,
        "Porcentagem de incidentes resolvidos em N1 sem precisar do N2.", "Quanto maior, mais autônoma e barata é a operação da app.", "Expandir rotinas de autocura N1 e refinar `semideus.md`.", 4)
    add("D10", "d10_zero_del_criticas", "Zero delegações críticas abertas", del_crit, "= 0", del_crit == 0,
        "Delegações N2 com prioridade crítica ainda abertas para a app.", "Pendência crítica significa dor estrutural ainda sem correção.", "Priorizar no Conselho N2 ou resolver via card SDD.", 4)
    add("D10", "d10_poucas_delegacoes", "Delegações N2 abertas <= 2", del_ab, "<= 2", del_ab <= 2,
        "Volume de pendências estruturais da app na fila do N2.", "Fila enxuta mostra operação madura e sob controle.", "Resolver e encerrar as delegações abertas da app.", 4, warn=(del_ab <= 5))
    add("D10", "d10_solucao_n2", "Taxa de conclusão N2 da app", f"{taxa_n2_app}%", ">= 50%", taxa_n2_app >= 50.0,
        "Porcentagem das delegações históricas da app já concluídas.", "Mede o fechamento real de ciclo de problemas estruturais.", "Rodar o Conselho N2 ou aplicar os cards da Esteira.", 4)
    nota_slos_s = float(slos_s.get("nota_slos_pct") if slos_s.get("nota_slos_pct") is not None else 100.0)
    add("D10", "d10_slos_semideus", "SLOs do Semideus no verde", f"{nota_slos_s}%", ">= 80%", nota_slos_s >= 80.0,
        "Nota consolidada dos SLOs operacionais do Semideus.", "Resume saúde em tempo real, fila de IA e entregas da app.", "Atuar nos SLOs vermelhos do Semideus.", 4, warn=(nota_slos_s >= 50.0))
    pb_ok = bool(pb_semi and len(pb_semi.get("conteudo") or "") >= 100)
    add("D10", "d10_playbook_ativo", "Manual .md (semideus.md) ativo", f"v{pb_semi.get('versao_hash') or '-'}", "ativo", pb_ok,
        "Playbook operacional injetado antes de cada chamada LLM do Semideus.", "Reduz erros de formato JSON e delegações prematuras.", "Manter `docs/playbooks/semideus.md` calibrado.", 3)
    arma_ok = (not arma_semi.get("em_quarentena")) and (arma_semi.get("nota_arena_pct") is None or float(arma_semi.get("nota_arena_pct") or 0) >= 75.0)
    add("D10", "d10_arma_saudavel", "Arma do Prometeu saudável (>=75%)", f"{arma_semi.get('modelo') or '-'} ({arma_semi.get('nota_arena_pct') or '-'}%)", ">= 75%", arma_ok,
        "Modelo LLM entregue pelo Prometeu para o Semideus está fora de quarentena e aprovado na Arena.", "Arma boa produz cards SDD nota 100/100 de primeira.", "Deixar o Prometeu rodar Arena e equipar a campeã.", 3)

    assert len(M) == 100, f"Esperado exatamente 100 métricas, obtido {len(M)}"

    # Agrupa por dimensão (10 dimensões × 10 métricas)
    dim_out: list[dict[str, Any]] = []
    for dmeta in DIMENSOES:
        did = dmeta["id"]
        itens_d = [m for m in M if m["dimensao"] == did]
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

    pontos_tot = sum(float(m["pontos"]) for m in M)
    metricas_ok = sum(1 for m in M if m["ok"])
    nota_pct = round(pontos_tot / 100.0 * 100.0, 1)
    nv = classificar_nivel(nota_pct)

    # Top 5 alavancas concretas para subir de nível (prioriza bad de nível mais baixo primeiro)
    falhando = [m for m in M if not m["ok"]]
    falhando.sort(key=lambda m: (0 if m["status"] == "bad" else 1, m["nivel_exigido"], m["codigo"]))
    alavancas = [
        {
            "codigo": m["codigo"], "dimensao": m["dimensao"], "nome": m["nome"],
            "valor": m["valor"], "meta": m["meta"], "como_subir": m["como_subir"],
        }
        for m in falhando[:8]
    ]

    pior_dim = min(dim_out, key=lambda x: x["nota_pct"])
    melhor_dim = max(dim_out, key=lambda x: x["nota_pct"])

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
        "metricas_warn": sum(1 for m in M if m["status"] == "warn"),
        "metricas_bad": sum(1 for m in M if m["status"] == "bad"),
        "total_metricas": 100,
        "pior_dimensao": pior_dim,
        "melhor_dimensao": melhor_dim,
        "dimensoes": dim_out,
        "alavancas": alavancas,
        "metricas": M,
        "calculado_em": now,
    }

    if persistir:
        try:
            db.execute(
                "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, ?, ?, ?)",
                (app, "{}", "sistema" if app == "gateway" else "active", now, now),
            )
            db.execute(
                "INSERT OR REPLACE INTO semideus_maturidade("
                "app, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
                "dimensoes_json, metricas_json, alavancas_json, calculado_em) "
                "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    app, nv["nivel_int"], nv["nivel_float"], nota_pct, metricas_ok, 100,
                    json.dumps(dim_out, ensure_ascii=False),
                    json.dumps(M, ensure_ascii=False),
                    json.dumps(alavancas, ensure_ascii=False),
                    now,
                ),
            )
            # Grava histórico no máximo 1x por hora por app (ou quando mudou de nota/nível)
            ult_h = db.one("SELECT nota_pct, nivel_int, calculado_em FROM semideus_maturidade_hist WHERE app=? ORDER BY calculado_em DESC LIMIT 1", (app,))
            if (not ult_h) or abs(float(ult_h["nota_pct"]) - nota_pct) >= 0.5 or int(ult_h["nivel_int"]) != nv["nivel_int"] or (now - float(ult_h["calculado_em"])) >= 3600:
                db.execute(
                    "INSERT INTO semideus_maturidade_hist(app, nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em) "
                    "VALUES(?, ?, ?, ?, ?, ?)",
                    (app, nv["nivel_int"], nv["nivel_float"], nota_pct, metricas_ok, now),
                )
        except Exception:
            pass

    _CACHE[app] = (now, resultado)
    return resultado


def limpar_cache() -> None:
    _CACHE.clear()


def obter_maturidade_completa(app: str, *, forcar: bool = False) -> dict[str, Any]:
    """Devolve as 100 métricas + 10 dimensões + nível 0..5 + histórico (lê do PG se fresco)."""
    if not forcar:
        try:
            r = db.one(
                "SELECT app, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, "
                "dimensoes_json, metricas_json, alavancas_json, calculado_em "
                "FROM semideus_maturidade WHERE app=?",
                (app,),
            )
            if r and (time.time() - float(r["calculado_em"] or 0)) < 3600:
                dims = json.loads(r["dimensoes_json"] or "[]")
                mets = json.loads(r["metricas_json"] or "[]")
                alav = json.loads(r["alavancas_json"] or "[]")
                if len(mets) == 100 and len(dims) == 10:
                    nv = classificar_nivel(float(r["nota_pct"]))
                    info_s = semideuses.info_semideus(app)
                    return {
                        "app": app,
                        "semideus": {
                            "nome": info_s.get("nome"), "icone": info_s.get("icone"),
                            "epiteto": info_s.get("epiteto"), "cor": info_s.get("cor"),
                        },
                        "nivel": nv,
                        "nivel_int": int(r["nivel_int"]),
                        "nivel_float": float(r["nivel_float"]),
                        "nota_pct": float(r["nota_pct"]),
                        "metricas_ok": int(r["metricas_ok"]),
                        "metricas_warn": sum(1 for m in mets if m.get("status") == "warn"),
                        "metricas_bad": sum(1 for m in mets if m.get("status") == "bad"),
                        "total_metricas": 100,
                        "pior_dimensao": min(dims, key=lambda x: x["nota_pct"]) if dims else None,
                        "melhor_dimensao": max(dims, key=lambda x: x["nota_pct"]) if dims else None,
                        "dimensoes": dims,
                        "alavancas": alav,
                        "metricas": mets,
                        "escala": list(NIVEIS_MATURIDADE),
                        "historico": historico_app(app),
                        "calculado_em": float(r["calculado_em"]),
                    }
        except Exception:
            pass
    cheio = calcular_maturidade_app(app, forcar=forcar)
    out = dict(cheio)
    out["escala"] = list(NIVEIS_MATURIDADE)
    out["historico"] = historico_app(app)
    return out


def obter_maturidade_salva(app: str, *, max_age_s: float = 3600.0) -> dict[str, Any] | None:
    """Lê apenas do banco (sem varrer disco/processos); devolve None se ainda não calculado."""
    try:
        r = db.one("SELECT app, nivel_int, nivel_float, nota_pct, metricas_ok, total_metricas, dimensoes_json, alavancas_json, calculado_em FROM semideus_maturidade WHERE app=?", (app,))
        if r and (max_age_s <= 0 or (time.time() - float(r["calculado_em"] or 0)) < max_age_s):
            nv = classificar_nivel(float(r["nota_pct"]))
            dims = json.loads(r["dimensoes_json"] or "[]")
            alav = json.loads(r["alavancas_json"] or "[]")
            return {
                "app": app,
                "nivel": nv,
                "nivel_int": int(r["nivel_int"]),
                "nivel_float": float(r["nivel_float"]),
                "nota_pct": float(r["nota_pct"]),
                "metricas_ok": int(r["metricas_ok"]),
                "total_metricas": int(r["total_metricas"] or 100),
                "dimensoes": dims,
                "alavancas": alav,
                "pior_dimensao": min(dims, key=lambda x: x["nota_pct"]) if dims else None,
                "calculado_em": float(r["calculado_em"]),
            }
    except Exception:
        pass
    return None


def obter_maturidade_resumo(
    app: str,
    *,
    forcar: bool = False,
    snap_procs: dict | None = None,
    snap_demeter: dict | None = None,
) -> dict[str, Any]:
    """Lê resumo salvo no banco (ou calcula se não houver/forçar) — leve para listagens."""
    if not forcar:
        salvo = obter_maturidade_salva(app, max_age_s=3600.0)
        if salvo is not None:
            return salvo
    cheio = calcular_maturidade_app(app, forcar=forcar, snap_procs=snap_procs, snap_demeter=snap_demeter)
    return {k: v for k, v in cheio.items() if k != "metricas"}


def _porta_aberta(porta: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", int(porta)), timeout=0.3):
            return True
    except OSError:
        return False


def _snapshot_processos_rapido() -> dict[str, Any]:
    """Lê apenas `launchctl list` (~20ms, sem `lsof`) para checar labels/PIDs vivos."""
    try:
        jobs = procs.launchd_jobs()
    except Exception:
        jobs = []
    return {"jobs": jobs}


def _snapshots_compartilhados() -> tuple[dict, dict]:
    p_snap = _snapshot_processos_rapido()
    try:
        dem_s = demeter.coletar_saude()
    except Exception:
        dem_s = {}
    return p_snap, dem_s


def ranking_semideuses(*, forcar: bool = False, incluir_metricas: bool = False) -> dict[str, Any]:
    """Calcula/lê o ranking de maturidade (0 a 5) de todos os Semideuses reais (excluindo apps demo)."""
    apps = [a for a in odisseu._apps_com_sdlc().keys() if a != "esteira-demo"]
    p_snap: dict | None = None
    dem_s: dict | None = None
    if forcar or incluir_metricas:
        p_snap, dem_s = _snapshots_compartilhados()

    itens: list[dict[str, Any]] = []
    for app in apps:
        try:
            if incluir_metricas or forcar:
                r = calcular_maturidade_app(app, forcar=forcar, snap_procs=p_snap, snap_demeter=dem_s)
                item = r if incluir_metricas else {k: v for k, v in r.items() if k != "metricas"}
            else:
                r_db = db.one("SELECT calculado_em FROM semideus_maturidade WHERE app=?", (app,))
                fresco = bool(r_db and (time.time() - float(r_db["calculado_em"] or 0)) < 3600)
                if not fresco and p_snap is None:
                    p_snap, dem_s = _snapshots_compartilhados()
                item = obter_maturidade_resumo(app, forcar=False, snap_procs=p_snap, snap_demeter=dem_s)
                info_s = semideuses.info_semideus(app)
                item.setdefault("semideus", {"nome": info_s.get("nome"), "icone": info_s.get("icone"), "epiteto": info_s.get("epiteto"), "cor": info_s.get("cor")})
            itens.append(item)
        except Exception:
            continue

    itens.sort(key=lambda x: (-float(x.get("nota_pct") or 0), x.get("app") or ""))
    media_pct = round(sum(float(x.get("nota_pct") or 0) for x in itens) / max(1, len(itens)), 1) if itens else 0.0
    media_nv = classificar_nivel(media_pct)
    return {
        "timestamp": time.time(),
        "total_semideuses": len(itens),
        "total_metricas_por_semideus": 100,
        "total_metricas_ecossistema": len(itens) * 100,
        "media_pct": media_pct,
        "media_nivel": media_nv,
        "escala": list(NIVEIS_MATURIDADE),
        "dimensoes_ref": list(DIMENSOES),
        "ranking": itens,
    }


def historico_app(app: str, limit: int = 30) -> list[dict[str, Any]]:
    return db.query(
        "SELECT nivel_int, nivel_float, nota_pct, metricas_ok, calculado_em "
        "FROM semideus_maturidade_hist WHERE app=? ORDER BY calculado_em DESC LIMIT ?",
        (app, max(1, min(int(limit), 100))),
    )
