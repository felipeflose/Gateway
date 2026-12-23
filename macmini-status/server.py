#!/usr/bin/env python3
"""
Python Background Process Manager Backend & Web Server
Provides REST API endpoints for monitoring, controlling, auto-starting,
and owning Python processes on macOS (with LaunchAgent keep-alive handling).
"""

import os
import sys
import json
import signal
import subprocess
import urllib.parse
import time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
SCRIPTS_DIR = BASE_DIR / "scripts"
LOGS_DIR = BASE_DIR / "logs"
CONFIG_DIR = BASE_DIR / "config"

LOGS_DIR.mkdir(exist_ok=True)
SCRIPTS_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)
CONFIG_DIR.mkdir(exist_ok=True)

CONFIG_FILE = CONFIG_DIR / "apps.json"

# Registry of processes spawned by PyMonitor
MANAGED_PROCESSES = {}

def force_kill_process_tree(target_pid):
    """Forcefully kill target_pid and all of its child processes using SIGKILL (kill -9)."""
    try:
        out = subprocess.check_output(["pgrep", "-P", str(target_pid)], text=True, stderr=subprocess.DEVNULL)
        children = [int(p) for p in out.strip().split() if p.isdigit()]
        for c_pid in children:
            force_kill_process_tree(c_pid)
    except Exception:
        pass

    try:
        os.kill(target_pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except Exception:
        subprocess.call(["kill", "-9", str(target_pid)], stderr=subprocess.DEVNULL)

def stop_launchd_service_if_any(pid):
    """If process is kept alive by macOS launchd (LaunchAgent), unload it so launchd stops resurrecting it."""
    try:
        out = subprocess.check_output(["launchctl", "list"], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            parts = line.strip().split()
            if len(parts) >= 3 and parts[0] == str(pid):
                service_label = parts[2]
                subprocess.call(["launchctl", "stop", service_label], stderr=subprocess.DEVNULL)
                
                plist_path = Path.home() / f"Library/LaunchAgents/{service_label}.plist"
                if plist_path.exists():
                    subprocess.call(["launchctl", "unload", str(plist_path)], stderr=subprocess.DEVNULL)
                break
    except Exception:
        pass

def start_managed_app(executable_or_script, args="", cwd=None, custom_name=None):
    """Spawn a process under PyMonitor ownership and capture logs."""
    target_path = Path(executable_or_script)
    if not target_path.is_absolute():
        target_path = (BASE_DIR / executable_or_script).resolve()

    working_dir = str(cwd) if cwd and Path(cwd).exists() else str(target_path.parent)

    cmd = []
    if target_path.suffix == ".py":
        cmd = [sys.executable, str(target_path)]
    else:
        cmd = [str(target_path)]

    if args:
        cmd.extend(args.split())

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        cwd=working_dir
    )

    log_path = LOGS_DIR / f"pid_{proc.pid}.log"

    import threading
    def log_writer(p, lpath):
        with open(lpath, "a", encoding="utf-8") as f:
            for line in p.stdout:
                f.write(line)
                f.flush()

    t = threading.Thread(target=log_writer, args=(proc, log_path), daemon=True)
    t.start()

    script_name = custom_name or target_path.name

    MANAGED_PROCESSES[proc.pid] = {
        "pid": proc.pid,
        "script": str(target_path),
        "custom_name": script_name,
        "log_path": str(log_path),
        "process": proc,
        "start_time": time.time()
    }
    return proc.pid, script_name

def auto_start_configured_apps():
    """Auto-start applications configured in config/apps.json upon PyMonitor launch."""
    if not CONFIG_FILE.exists():
        return

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            apps = json.load(f)

        for app in apps:
            if not app.get("auto_start", False):
                continue
            
            script_path = app.get("script_path")
            args = app.get("args", "")
            cwd = app.get("cwd")
            name = app.get("name")

            if script_path and Path(script_path).exists():
                try:
                    pid, sname = start_managed_app(script_path, args=args, cwd=cwd, custom_name=name)
                    print(f"[Auto-Start] Aplicação '{name}' iniciada sob domínio do PyMonitor (PID: {pid})")
                except Exception as ex:
                    print(f"[Auto-Start Error] Falha ao iniciar '{name}': {ex}", file=sys.stderr)
    except Exception as e:
        print(f"[Auto-Start Error] Erro lendo apps.json: {e}", file=sys.stderr)

def get_app_metadata(command_str, script_name, script_path):
    """Identify application friendly name and detailed description based on execution context."""
    cmd_lower = command_str.lower()
    path_lower = (script_path or "").lower()

    if "obsidian_graph_app" in cmd_lower or "obsidian_graph_app" in path_lower or ("python" in cmd_lower and "app.py" in cmd_lower):
        return {
            "app_name": "Obsidian Graph App & Agent Health",
            "description": "Visualizador de grafos de notas do Obsidian integrado ao Ollama (IA Local) e métricas do sistema."
        }
    elif "flose" in cmd_lower or "floseup" in path_lower or "uvicorn" in cmd_lower:
        return {
            "app_name": "FLOSE AEOS (Sistema Agêntico)",
            "description": "Sistema Operacional Empresarial Autônomo baseado em Agentes Cognitivos de Inteligência Artificial."
        }
    elif "server.py" in cmd_lower:
        return {
            "app_name": "PyMonitor Manager",
            "description": "Painel de controle Web para monitorar, ligar e desligar processos Python em segundo plano."
        }
    elif "sample_task.py" in cmd_lower:
        return {
            "app_name": "Sample Task (Teste em 2º Plano)",
            "description": "Script de teste com loops de tarefas simuladas executando periodicamente."
        }
    elif "data_collector.py" in cmd_lower:
        return {
            "app_name": "Coletor de Dados de Sensores",
            "description": "Script de coleta periódica com leituras simuladas de sensores."
        }
    
    name = script_name if script_name and script_name != "Python Process" else "Aplicação Python"
    return {
        "app_name": name,
        "description": f"Processo Python do sistema em execução: {command_str}"
    }

def get_running_python_processes():
    """Scan system for all running Python processes using macOS/Linux ps command."""
    processes = []
    current_pid = os.getpid()
    found_pids = set()
    ps_permission_error = False

    commands_to_try = [
        ["ps", "-ax", "-o", "pid,ppid,%cpu,%mem,etime,command"],
        ["ps", "-eo", "pid,ppid,%cpu,%mem,etime,command"],
        ["ps", "aux"]
    ]

    raw_output = None
    for cmd in commands_to_try:
        try:
            raw_output = subprocess.check_output(cmd, text=True, stderr=subprocess.PIPE)
            if raw_output:
                break
        except subprocess.CalledProcessError:
            continue
        except PermissionError:
            ps_permission_error = True
            break
        except Exception:
            continue

    if raw_output:
        lines = raw_output.strip().split("\n")
        
        if len(lines) > 1:
            for line in lines[1:]:
                parts = line.strip().split(None, 5)
                if len(parts) < 6:
                    continue

                pid_str, ppid_str, cpu_str, mem_str, etime_str, command_str = parts

                cmd_lower = command_str.lower()
                if "python" not in cmd_lower and ".py" not in cmd_lower:
                    continue

                try:
                    pid = int(pid_str)
                    ppid = int(ppid_str)
                    cpu = float(cpu_str)
                    mem = float(mem_str)
                except ValueError:
                    continue

                found_pids.add(pid)

                cmd_args = command_str.split()
                script_name = "Python Process"
                script_path = ""

                for arg in cmd_args:
                    if arg.endswith(".py"):
                        script_path = arg
                        script_name = Path(arg).name
                        break
                
                if script_name == "Python Process" and len(cmd_args) > 0:
                    script_name = Path(cmd_args[0]).name

                is_self = (pid == current_pid)
                is_managed = (pid in MANAGED_PROCESSES)

                meta = get_app_metadata(command_str, script_name, script_path)

                processes.append({
                    "pid": pid,
                    "ppid": ppid,
                    "cpu": cpu,
                    "mem": mem,
                    "etime": etime_str,
                    "command": command_str,
                    "script_name": script_name,
                    "script_path": script_path,
                    "app_name": meta["app_name"],
                    "description": meta["description"],
                    "is_self": is_self,
                    "is_managed": is_managed,
                    "log_file": str(LOGS_DIR / f"pid_{pid}.log") if is_managed else None
                })

    dead_managed = []
    for m_pid, m_info in MANAGED_PROCESSES.items():
        proc = m_info.get("process")
        poll_res = proc.poll() if proc else None
        
        if poll_res is not None:
            dead_managed.append(m_pid)
            continue

        if m_pid not in found_pids:
            uptime_sec = int(time.time() - m_info.get("start_time", time.time()))
            etime_str = f"{uptime_sec // 60:02d}:{uptime_sec % 60:02d}"

            script_path = m_info.get("script", "")
            script_name = m_info.get("custom_name") or Path(script_path).name
            cmd_str = f"{sys.executable} {script_path}"
            meta = get_app_metadata(cmd_str, script_name, script_path)

            processes.append({
                "pid": m_pid,
                "ppid": current_pid,
                "cpu": 0.0,
                "mem": 0.0,
                "etime": etime_str,
                "command": cmd_str,
                "script_name": script_name,
                "script_path": script_path,
                "app_name": meta["app_name"],
                "description": meta["description"],
                "is_self": False,
                "is_managed": True,
                "log_file": m_info.get("log_path")
            })

    for d_pid in dead_managed:
        MANAGED_PROCESSES.pop(d_pid, None)

    return processes, ps_permission_error

def get_available_scripts():
    """List python scripts available in workspace, scripts directory and apps.json presets."""
    scripts = []
    seen_paths = set()

    # Read configured apps from apps.json
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                apps = json.load(f)
            for app in apps:
                sp = app.get("script_path")
                if sp and Path(sp).exists():
                    resolved = str(Path(sp).resolve())
                    seen_paths.add(resolved)
                    scripts.append({
                        "name": app.get("name", Path(sp).name),
                        "path": resolved,
                        "args": app.get("args", ""),
                        "cwd": app.get("cwd"),
                        "relative": sp
                    })
        except Exception:
            pass

    # Read scripts from scripts/ and BASE_DIR
    search_dirs = [SCRIPTS_DIR, BASE_DIR]
    for search_dir in search_dirs:
        if not search_dir.exists():
            continue
        for p in search_dir.glob("*.py"):
            if p.name in ("server.py", "test_backend.py"):
                continue
            resolved = str(p.resolve())
            if resolved in seen_paths:
                continue
            seen_paths.add(resolved)

            scripts.append({
                "name": p.name,
                "path": resolved,
                "args": "",
                "cwd": str(p.parent),
                "relative": str(p.relative_to(BASE_DIR)) if p.is_relative_to(BASE_DIR) else p.name
            })
    return scripts

class RequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        try:
            status_code = int(args[1]) if len(args) > 1 else 200
        except (ValueError, TypeError, IndexError):
            status_code = 200
        if "API" in self.path or status_code >= 400:
            super().log_message(format, *args)

    def _send_json(self, data, status=200):
        body = json.dumps(data, indent=2).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_error(self, message, status=400):
        self._send_json({"error": message, "success": False}, status=status)

    def _serve_file(self, file_path, content_type):
        if not file_path.exists() or not file_path.is_file():
            self.send_error(404, "File Not Found")
            return
        
        with open(file_path, 'rb') as f:
            content = f.read()

        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self._serve_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
            return
        elif path == "/style.css":
            self._serve_file(STATIC_DIR / "style.css", "text/css; charset=utf-8")
            return
        elif path == "/app.js":
            self._serve_file(STATIC_DIR / "app.js", "application/javascript; charset=utf-8")
            return

        if path == "/api/processes":
            procs, ps_err = get_running_python_processes()
            total_cpu = sum(p["cpu"] for p in procs)
            total_mem = sum(p["mem"] for p in procs)
            
            self._send_json({
                "success": True,
                "server_pid": os.getpid(),
                "ps_permission_error": ps_err,
                "summary": {
                    "count": len(procs),
                    "total_cpu": round(total_cpu, 1),
                    "total_mem": round(total_mem, 1)
                },
                "processes": procs
            })
            return

        elif path == "/api/available_scripts":
            scripts = get_available_scripts()
            self._send_json({"success": True, "scripts": scripts})
            return

        elif path == "/api/process/logs":
            query = urllib.parse.parse_qs(parsed.query)
            pid = query.get('pid', [None])[0]

            if not pid:
                self._send_error("Missing pid parameter")
                return

            log_file = LOGS_DIR / f"pid_{pid}.log"
            if not log_file.exists():
                self._send_json({
                    "success": True, 
                    "logs": f"Arquivo de log para PID {pid} ainda não foi criado ou o processo é do sistema."
                })
                return

            try:
                with open(log_file, "r", encoding="utf-8", errors="replace") as f:
                    lines = f.readlines()
                    last_lines = "".join(lines[-200:])
                self._send_json({"success": True, "pid": int(pid), "logs": last_lines})
            except Exception as e:
                self._send_error(f"Erro ao ler arquivo de log: {e}")
            return

        self.send_error(404, "Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        content_len = int(self.headers.get('Content-Length', 0))
        post_bytes = self.rfile.read(content_len) if content_len > 0 else b'{}'
        
        try:
            body = json.loads(post_bytes.decode('utf-8'))
        except Exception:
            body = {}

        if path == "/api/process/stop":
            pid = body.get("pid")

            if not pid:
                self._send_error("PID é obrigatório")
                return

            try:
                pid = int(pid)
                if pid == os.getpid():
                    self._send_error("Não é possível desligar o próprio servidor de gerenciamento!")
                    return

                stop_launchd_service_if_any(pid)
                force_kill_process_tree(pid)

                if pid in MANAGED_PROCESSES:
                    m_info = MANAGED_PROCESSES.pop(pid, None)
                    proc = m_info.get("process") if m_info else None
                    if proc:
                        try:
                            proc.kill()
                        except Exception:
                            pass

                self._send_json({
                    "success": True,
                    "message": f"Processo #{pid} desligado com sucesso."
                })
            except PermissionError:
                self._send_error(f"Permissão negada pelo macOS ao tentar desligar o PID #{pid}.", status=403)
            except Exception as e:
                self._send_error(f"Erro ao desligar processo #{pid}: {str(e)}")
            return

        elif path == "/api/process/recreate_all":
            recreated = []
            if CONFIG_FILE.exists():
                try:
                    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                        apps = json.load(f)

                    procs, _ = get_running_python_processes()
                    
                    for app in apps:
                        script_path = app.get("script_path")
                        args = app.get("args", "")
                        cwd = app.get("cwd")
                        name = app.get("name")

                        for p in procs:
                            if not p["is_managed"] and not p["is_self"]:
                                if app["id"] == "obsidian_graph_app" and "app.py" in p["command"].lower():
                                    stop_launchd_service_if_any(p["pid"])
                                    force_kill_process_tree(p["pid"])
                                elif app["id"] == "flose_aeos" and ("flose" in p["command"].lower() or "uvicorn" in p["command"].lower()):
                                    stop_launchd_service_if_any(p["pid"])
                                    force_kill_process_tree(p["pid"])

                        pid, sname = start_managed_app(script_path, args=args, cwd=cwd, custom_name=name)
                        recreated.append(f"{name} (PID #{pid})")

                except Exception as ex:
                    self._send_error(f"Erro ao recriar processos: {ex}")
                    return

            self._send_json({
                "success": True,
                "message": f"Processos recriados sob o domínio do PyMonitor: {', '.join(recreated)}"
            })
            return

        elif path == "/api/process/start":
            script_path = body.get("script_path", "").strip()
            args = body.get("args", "").strip()
            cwd = body.get("cwd")

            if not script_path:
                self._send_error("Caminho do script (.py) é obrigatório")
                return

            full_path = Path(script_path)
            if not full_path.is_absolute():
                full_path = (BASE_DIR / script_path).resolve()

            if not full_path.exists():
                self._send_error(f"Arquivo não encontrado: {script_path}")
                return

            try:
                pid, sname = start_managed_app(full_path, args=args, cwd=cwd)
                self._send_json({
                    "success": True,
                    "pid": pid,
                    "script_name": sname,
                    "message": f"Script {sname} ligado com sucesso sob o PyMonitor (PID #{pid})."
                })
            except Exception as e:
                self._send_error(f"Erro ao iniciar o script: {str(e)}")
            return

        elif path == "/api/script/create":
            filename = body.get("filename", "").strip()
            code = body.get("code", "")

            if not filename or not filename.endswith(".py"):
                self._send_error("Nome do arquivo deve terminar com .py")
                return

            target = SCRIPTS_DIR / filename
            try:
                with open(target, "w", encoding="utf-8") as f:
                    f.write(code)
                self._send_json({
                    "success": True,
                    "message": f"Script {filename} criado com sucesso!",
                    "path": str(target.resolve())
                })
            except Exception as e:
                self._send_error(f"Erro ao salvar script: {e}")
            return

        self.send_error(404, "Not Found")

def run(port=8000):
    server_address = ('127.0.0.1', port)  # só neste Mac (antes: todas as interfaces, aberto na rede)
    httpd = ThreadingHTTPServer(server_address, RequestHandler)
    print(f"==================================================")
    print(f" Servidor PyMonitor PRO Ativo (Com Suporte a LaunchAgent) ")
    print(f" Acesse no navegador: http://localhost:{port}")
    print(f"==================================================")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nDesligando servidor...")
        httpd.server_close()

if __name__ == "__main__":
    port = 8000
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            pass
    run(port)
