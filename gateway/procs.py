"""Controle do que roda no Mac: jobs do launchd, processos, portas. Ligar/desligar apps."""
from __future__ import annotations

import json
import os
import signal
import re
import subprocess
import time
from pathlib import Path
from typing import Optional

from . import ambiente, audit, config, db, registry

UID = os.getuid()
AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
SELF_PID = os.getpid()


def _run(cmd: list[str], timeout: float = 10) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as e:  # noqa: BLE001
        return 1, str(e)


def launchd_jobs(include_apple: bool = False) -> list[dict]:
    code, out = _run(["launchctl", "list"])
    jobs = []
    for line in out.splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        pid, last, label = parts
        if not include_apple and (label.startswith("com.apple.") or label.startswith("application.")):
            continue
        plist = AGENTS_DIR / f"{label}.plist"
        jobs.append({
            "label": label,
            "pid": int(pid) if pid.strip().isdigit() else None,
            "last_exit": last,
            "plist": str(plist) if plist.exists() else None,
            "loaded": True,
        })
    loaded = {j["label"] for j in jobs}
    # plists instalados mas descarregados (desligados)
    if AGENTS_DIR.exists():
        for p in sorted(AGENTS_DIR.glob("*.plist")):
            if p.stem not in loaded:
                jobs.append({"label": p.stem, "pid": None, "last_exit": None, "plist": str(p), "loaded": False})
    return jobs


def listening_ports() -> dict[int, list[dict]]:
    """pid -> [{port, addr}]"""
    code, out = _run(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-F", "pn"], timeout=15)
    res: dict[int, list[dict]] = {}
    pid = None
    for line in out.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            addr = line[1:]
            port = addr.rsplit(":", 1)[-1]
            if port.isdigit():
                entry = {"port": int(port), "addr": addr, "public": not addr.startswith(("127.", "[::1]", "localhost"))}
                if entry not in res.setdefault(pid, []):
                    res[pid].append(entry)
    return res


def processes(only_user: bool = True) -> list[dict]:
    code, out = _run(["ps", "-axo", "pid=,ppid=,uid=,%cpu=,rss=,etime=,command="], timeout=15)
    ports = listening_ports()
    rows = []
    for line in out.splitlines():
        parts = line.split(None, 6)
        if len(parts) < 7:
            continue
        pid, ppid, uid, cpu, rss, etime, cmd = parts
        if only_user and int(uid) != UID:
            continue
        if "/System/" in cmd or cmd.startswith(("/usr/libexec", "/usr/sbin", "/sbin")):
            continue
        rows.append({"pid": int(pid), "ppid": int(ppid), "cpu": float(cpu), "rss_mb": round(int(rss) / 1024, 1),
                     "etime": etime, "command": cmd[:400], "ports": ports.get(int(pid), [])})
    return rows


def snapshot() -> dict:
    """Tudo que roda, com dono (app do registro) quando dá para saber."""
    jobs = launchd_jobs()
    procs = processes()
    by_pid = {p["pid"]: p for p in procs}
    apps = registry.all_apps()
    owner_by_label, owner_by_match = {}, []
    for a in apps:
        for p in a["manifest"].get("processes", []):
            if p.get("label"):
                owner_by_label[p["label"]] = a["name"]
            if p.get("match"):
                owner_by_match.append((p["match"], a["name"]))
    for j in jobs:
        j["app"] = owner_by_label.get(j["label"])
        if j["pid"] and j["pid"] in by_pid:
            by_pid[j["pid"]]["label"] = j["label"]
            by_pid[j["pid"]]["app"] = j["app"]
    for p in procs:
        if not p.get("app"):
            p["app"] = next((n for m, n in owner_by_match if m in p["command"]), None)
    total_rss = sum(p["rss_mb"] for p in procs)
    public = [{"pid": p["pid"], "command": p["command"][:120], **port}
              for p in procs for port in p["ports"] if port["public"]]
    return {"ts": time.time(), "jobs": jobs, "processes": sorted(procs, key=lambda p: -p["rss_mb"]),
            "total_rss_mb": round(total_rss, 1), "public_ports": public}


# ---------- ações ----------

def _is_protected_pid(pid: int) -> bool:
    if pid in (0, 1, SELF_PID, os.getppid()):
        return True
    code, out = _run(["ps", "-o", "command=", "-p", str(pid)])
    return any(h in out.lower() for h in config.PROTECTED_PROCESS_HINTS)


def kill_tree(pid: int, *, force: bool = False, grace: float = 5.0) -> dict:
    if not force and _is_protected_pid(pid):
        return {"ok": False, "error": "processo protegido (gateway/postgres/openmetadata); use force"}
    code, out = _run(["pgrep", "-P", str(pid)])
    children = [int(x) for x in out.split() if x.isdigit()]
    for c in children:
        kill_tree(c, force=True, grace=grace)
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return {"ok": True, "pid": pid, "note": "já tinha saído"}
    except PermissionError as e:
        return {"ok": False, "error": str(e)}
    end = time.time() + grace
    while time.time() < end:
        try:
            os.kill(pid, 0)
            time.sleep(0.2)
        except ProcessLookupError:
            return {"ok": True, "pid": pid, "signal": "TERM"}
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    return {"ok": True, "pid": pid, "signal": "KILL"}


def _mark_intent(label: Optional[str] = None, app: Optional[str] = None, stopped: bool = True) -> None:
    """Lembra que a parada foi de propósito, para o vigia não avisar 'caiu sozinha'."""
    from . import db
    names = [app] if app else [a["name"] for a in registry.all_apps()
                               if any(p.get("label") == label for p in a["manifest"].get("processes", []))]
    for n in names:
        db.kv_set(f"intent_stop:{n}", stopped or None)


def job_stop(label: str, *, force: bool = False) -> dict:
    if label in config.PROTECTED_LABELS and not force:
        return {"ok": False, "error": "job protegido (é o próprio gateway); use force"}
    _mark_intent(label=label)
    code, out = _run(["launchctl", "bootout", f"gui/{UID}/{label}"])
    ok = code == 0 or "No such process" in out or "Could not find" in out
    audit.record("procs", "job_stopped", target=label, direction="admin", status="ok" if ok else "error",
                 error=None if ok else out.strip())
    return {"ok": ok, "label": label, "output": out.strip()[:300]}


def job_start(label: str) -> dict:
    plist = AGENTS_DIR / f"{label}.plist"
    if not plist.exists():
        return {"ok": False, "error": f"plist não encontrado: {plist}"}
    _mark_intent(label=label, stopped=False)
    code, out = _run(["launchctl", "bootstrap", f"gui/{UID}", str(plist)])
    ok = code == 0 or "already" in out.lower() or "service already loaded" in out.lower()
    if ok:
        _run(["launchctl", "kickstart", f"gui/{UID}/{label}"])
    elif _run(["launchctl", "print", f"gui/{UID}/{label}"])[0] == 0:
        # já estava carregado: o bootstrap responde "5: Input/output error"; basta dar a partida
        ok = _run(["launchctl", "kickstart", f"gui/{UID}/{label}"])[0] == 0
    audit.record("procs", "job_started", target=label, direction="admin", status="ok" if ok else "error",
                 error=None if ok else out.strip())
    return {"ok": ok, "label": label, "output": out.strip()[:300]}


def job_restart(label: str) -> dict:
    code, out = _run(["launchctl", "kickstart", "-k", f"gui/{UID}/{label}"])
    audit.record("procs", "job_restarted", target=label, direction="admin", status="ok" if code == 0 else "error",
                 error=None if code == 0 else out.strip())
    return {"ok": code == 0, "label": label, "output": out.strip()[:300]}


def app_stop(name: str) -> dict:
    app = registry.get(name)
    if not app:
        return {"ok": False, "error": "app não registrada"}
    _mark_intent(app=name)
    results = []
    for p in app["manifest"].get("processes", []):
        if p.get("label"):
            results.append(job_stop(p["label"]))
        if p.get("match"):
            snap = processes()
            for pr in snap:
                if p["match"] in pr["command"] and pr["pid"] != SELF_PID:
                    results.append(kill_tree(pr["pid"]))
    audit.record("procs", "app_stopped", app=name, direction="admin")
    return {"ok": all(r.get("ok") for r in results) if results else True, "results": results}


def app_start(name: str) -> dict:
    app = registry.get(name)
    if not app:
        return {"ok": False, "error": "app não registrada"}
    _mark_intent(app=name, stopped=False)
    results = []
    for p in app["manifest"].get("processes", []):
        if p.get("label"):
            results.append(job_start(p["label"]))
        elif p.get("start_cmd"):
            logf = open(Path(config.ROOT, "logs", f"{name}.log"), "ab")
            subprocess.Popen(p["start_cmd"], shell=True, cwd=app["manifest"].get("repo_path") or None,
                             stdout=logf, stderr=logf, start_new_session=True)
            results.append({"ok": True, "started": p["start_cmd"]})
    audit.record("procs", "app_started", app=name, direction="admin")
    return {"ok": all(r.get("ok") for r in results) if results else True, "results": results}


_SEGREDO = re.compile(r"(gw_[A-Za-z0-9_-]{8,}|Bearer\s+[A-Za-z0-9._~+/=-]{8,}|"
                     r"(?i:(?:token|api[_-]?key|secret|password|senha)\s*[=:]\s*)[^\s'\"&,]{6,})")


def _mascarar(linha: str) -> str:
    return _SEGREDO.sub(lambda m: m.group(0)[:6] + "…[oculto]", linha)


def _tail(path: Path, linhas: int, max_bytes: int = 400_000) -> list[str]:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            tam = f.tell()
            f.seek(max(0, tam - max_bytes))
            txt = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    return [_mascarar(l) for l in txt.splitlines()[-linhas:]]


def _log_paths(label: str) -> dict[str, str]:
    """StandardOutPath/StandardErrorPath do plist do launchd."""
    import plistlib
    out: dict[str, str] = {}
    for base in (Path.home() / "Library/LaunchAgents", Path("/Library/LaunchAgents")):
        pl = base / f"{label}.plist"
        if pl.exists():
            try:
                d = plistlib.loads(pl.read_bytes())
                for k, nome in (("StandardOutPath", "stdout"), ("StandardErrorPath", "stderr")):
                    if d.get(k):
                        out[nome] = str(Path(d[k]).expanduser())
            except Exception:  # noqa: BLE001
                pass
            break
    return out


def app_logs(name: str, linhas: int = 200) -> dict:
    """Últimas linhas dos logs da app (só admin; segredos mascarados). Substitui o painel do macmini-status."""
    app = registry.get(name)
    if not app:
        return {"ok": False, "error": "app não registrada"}
    linhas = max(10, min(int(linhas), 2000))
    m = app["manifest"]
    fontes: list[tuple[str, Path]] = []
    for pr in m.get("processes", []):
        if pr.get("label"):
            for nome, caminho in _log_paths(pr["label"]).items():
                fontes.append((f"{pr['label']} · {nome}", Path(caminho)))
        elif pr.get("start_cmd"):
            fontes.append((f"{name} · saída", Path(config.ROOT, "logs", f"{name}.log")))
    for extra in m.get("logs") or []:          # manifesto pode apontar logs próprios: "logs": ["logs/app.log"]
        cam = Path(extra) if Path(extra).is_absolute() else Path(m.get("repo_path") or "/", extra)
        fontes.append((str(extra), cam))
    vistos, out = set(), []
    for titulo, cam in fontes:
        if str(cam) in vistos:
            continue
        vistos.add(str(cam))
        existe = cam.exists()
        out.append({"titulo": titulo, "arquivo": str(cam), "existe": existe,
                    "atualizado": cam.stat().st_mtime if existe else None,
                    "linhas": _tail(cam, linhas) if existe else []})
    audit.record("procs", "logs_viewed", app=name, direction="admin")
    return {"ok": True, "app": name, "logs": out}


def stop_all() -> dict:
    """Desliga todas as apps registradas (o gateway, Postgres e OpenMetadata ficam)."""
    out = {}
    for a in registry.all_apps():
        out[a["name"]] = app_stop(a["name"])
    audit.record("procs", "stop_all", direction="admin")
    return out


# Fora do launchd do usuário ou de app, mas sobe sozinho e roda IA para o Gateway.
_OLLAMA = "com.ollama.ollama"
# Sobras que não morrem com o job: cópias de QA/dev, Ollama aberto pelo app e OpenMetadata subido por nohup.
_SOBRAS = ("-m gateway.main", "ollama serve", "llama-server", "org.openmetadata.service.OpenMetadataApplication")


def desligar_tudo() -> dict:
    """Desliga o Gateway, as apps e a infra, e impede de voltar (launchctl disable), inclusive depois do boot.
    Não apaga nada. Quem estava ligado fica anotado para o scripts/religar.sh."""
    if ambiente.ambiente(os.environ) != "prod":
        return {"ok": False, "error": "só a prod desliga o Mac"}
    declarados, matches = set(), set()
    for linha in db.query("SELECT manifest FROM apps WHERE status <> 'removida'"):
        for p in json.loads(linha["manifest"]).get("processes", []):
            if p.get("label"):
                declarados.add(p["label"])
            if p.get("match"):
                matches.add(p["match"])
    alvos = [j for j in launchd_jobs()
             if j["label"].startswith("com.flose.") or j["label"] in declarados or j["label"] == _OLLAMA]

    def ordem(j):          # apps primeiro (o vigia do Falador antes de todos), infra depois, o gateway por último
        label = j["label"]
        if label == "com.flose.gateway":
            return 3
        if label.startswith("sh.brew.") or label in (_OLLAMA, "com.flose.openmetadata"):
            return 2
        return 0 if ("autoheal" in label or "watchdog" in label) else 1

    alvos.sort(key=lambda j: (ordem(j), j["label"]))
    Path(config.DATA_DIR, "desligado.txt").write_text(
        "".join(f"{j['label']}|{j['plist'] or ''}|{int(j['loaded'])}\n" for j in alvos))
    audit.record("procs", "desligar_tudo", direction="admin")
    for j in alvos:                       # desabilita todos antes: ninguém religa ninguém no meio
        _run(["launchctl", "disable", f"gui/{UID}/{j['label']}"])

    filhos = [int(x) for x in _run(["pgrep", "-P", str(SELF_PID)])[1].split() if x.isdigit()]
    for pid in filhos:
        kill_tree(pid, force=True, grace=2)
    for j in alvos:
        if j["loaded"] and j["label"] != "com.flose.gateway":
            _run(["launchctl", "bootout", f"gui/{UID}/{j['label']}"], timeout=60)
    for p in processes():
        if p["pid"] != SELF_PID and any(m in p["command"] for m in (*_SOBRAS, *matches)):
            kill_tree(p["pid"], force=True, grace=2)
    if any(j["label"] == "com.flose.gateway" for j in alvos):
        _run(["launchctl", "bootout", f"gui/{UID}/com.flose.gateway"])      # mata este processo
    return {"ok": True, "desligados": [j["label"] for j in alvos]}


def app_health(app: dict) -> dict:
    """Estado dos processos declarados no manifesto."""
    jobs = {j["label"]: j for j in launchd_jobs()}
    procs_ = None
    items = []
    for p in app["manifest"].get("processes", []):
        if p.get("label"):
            j = jobs.get(p["label"])
            items.append({"label": p["label"], "running": bool(j and j["pid"]), "loaded": bool(j and j["loaded"]),
                          "pid": j and j["pid"]})
        elif p.get("match"):
            if procs_ is None:
                procs_ = processes()
            pids = [x["pid"] for x in procs_ if p["match"] in x["command"]]
            items.append({"match": p["match"], "running": bool(pids), "pids": pids})
    running = any(i["running"] for i in items) if items else None
    return {"running": running, "items": items}


def port_owner(port: int) -> Optional[int]:
    for pid, ports in listening_ports().items():
        if any(p["port"] == port for p in ports):
            return pid
    return None
