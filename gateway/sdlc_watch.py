"""Watcher event-driven para specs: dispara pipeline ao salvar .md na caixa de specs."""
import os
import time
import threading
from pathlib import Path

print("[sdlc_watch] MÓDULO CARREGADO v2.1 - WATCHDOG DESABILITADO", flush=True)

# FORÇA DESABILITAR WATCHDOG
Observer = None

class FileSystemEventHandler:  # type: ignore[no-redef]
    pass

WATCHDOG_OK = False

from . import db, registry, audit
from .sdlc_caixa import passar as caixa_passar
from .sdlc_agente import _rodada, _jira
from .sdlc_validar import validar_e_ensaiar_spec


class SpecHandler(FileSystemEventHandler):
    """Handler para eventos de arquivo na caixa de specs."""
    
    def __init__(self, app_name: str, caixa_path: Path, jira, callback):
        self.app_name = app_name
        self.caixa_path = caixa_path
        self.jira = jira
        self.callback = callback
        self._ultimo = {}  # debounce: {caminho: timestamp}
    
    def on_modified(self, event):
        if event.is_directory:
            return
        if not event.src_path.endswith(".md"):
            return
        
        caminho = Path(event.src_path)
        # Debounce: ignora se modificou há menos de 2s
        agora = time.time()
        if caminho in self._ultimo and agora - self._ultimo[caminho] < 2:
            return
        self._ultimo[caminho] = agora
        
        print(f"[sdlc_watch] on_modified: {caminho}", flush=True)
        
        # Valida e ensaia antes de criar cards
        try:
            pasta_app = Path(os.path.expanduser(self.caixa_path.parent.parent.parent))  # ~/App
            resultado = validar_e_ensaiar_spec(str(caminho), pasta_app)
            if not resultado["ok"]:
                audit.record("sdlc", "spec_rejeitada", app=self.app_name, target=caminho.name,
                           error=f"{resultado['fase']}: {resultado.get('erro', resultado)}")
                print(f"[sdlc_watch] spec rejeitada: {caminho}", flush=True)
                return
        except Exception as e:
            audit.record("sdlc", "validacao_erro", app=self.app_name, target=caminho.name, error=str(e))
            print(f"[sdlc_watch] erro validação: {caminho} - {e}", flush=True)
            return
        
        # Spec válida: dispara callback (cria cards e processa)
        print(f"[sdlc_watch] spec válida, chamando callback: {caminho}", flush=True)
        self.callback(self.app_name, str(caminho), self.jira)


def iniciar_watcher(app_name: str, caixa_path: Path):
    """Inicia watcher para a caixa de specs de uma app."""
    if not WATCHDOG_OK:
        raise RuntimeError("watchdog não instalado (instale ou use o polling da esteira)")
    jira = _jira()
    
    def callback(app, spec_path, jira):
        # Passa pela caixa (cria cards) - SEM processar rodada se Jira limit
        from .sdlc_quebrar import criar_cards
        from .sdlc_parte import pedir
        criar = lambda a, e, c: criar_cards(a, e, c, jira, pedir)
        try:
            print(f"[sdlc_watch] callback chamado para {app}/{spec_path}", flush=True)
            caixa_passar(jira, apps=[registry.get(app)], criar=criar)
            print(f"[sdlc_watch] caixa_passar OK para {app}/{spec_path}", flush=True)
            # NÃO processa rodada aqui - deixa o worker polling fazer isso
            # _rodada(jira)  # removido para evitar rate limit
        except Exception as e:
            erro = str(e)
            print(f"[sdlc_watch] ERRO no callback: {erro}", flush=True)
            if "weekly limit" in erro.lower() or "rate limit" in erro.lower():
                audit.record("sdlc", "jira_limite", app=app, target=spec_path, error=erro)
                # Reagenda para tentar mais tarde (5 min)
                threading.Timer(300, lambda: callback(app, spec_path, jira)).start()
            else:
                audit.record("sdlc", "callback_erro", app=app, target=spec_path, error=erro)
    
    handler = SpecHandler(app_name, caixa_path, jira, callback)
    observer = Observer()
    observer.schedule(handler, str(caixa_path), recursive=False)
    observer.start()
    return observer


def iniciar_todos_watchers():
    """Inicia watchers para todas as apps com SDLC configurado."""
    if not WATCHDOG_OK:
        return []
    observers = []
    for app in registry.all_apps():
        m = app.get("manifest", {})
        s = m.get("sdlc") or {}
        epico = m.get("jira_epic") or ""
        if not s.get("pasta") or not epico:
            continue
        caixa = Path(os.path.expanduser(s["pasta"])) / "docs" / "specs" / "esteira"
        if not caixa.is_dir():
            caixa.mkdir(parents=True, exist_ok=True)
        obs = iniciar_watcher(app["name"], caixa)
        observers.append(obs)
    return observers


_workers = []


def start_event_worker():
    """Inicia worker event-driven (watchers + processamento imediato)."""
    global _workers
    event_val = os.environ.get("GATEWAY_SDLC_EVENT", "1")
    print(f"[sdlc_watch] start_event_worker CALLED: GATEWAY_SDLC_EVENT={event_val}", flush=True)
    import traceback
    traceback.print_stack()
    if event_val == "0":
        print("[sdlc_watch] Event-driven DESABILITADO", flush=True)
        return []
    if _workers:
        return _workers
    
    print("[sdlc_watch] Iniciando watchers...", flush=True)
    observers = iniciar_todos_watchers()
    _workers = observers
    
    # Thread de keep-alive e métricas
    def keep_alive():
        while True:
            time.sleep(60)
            # Verifica se observers estão vivos
            for obs in observers:
                if not obs.is_alive():
                    try:
                        audit.record("sdlc", "watcher_morto", status="erro")
                    except Exception:
                        pass  # ignora erros de DB
    
    t = threading.Thread(target=keep_alive, name="sdlc-watch-keepalive", daemon=True)
    t.start()
    _workers.append(t)
    
    return _workers


def stop_event_worker():
    """Para todos os watchers."""
    global _workers
    for w in _workers:
        if hasattr(w, 'stop'):
            w.stop()
        if hasattr(w, 'join'):
            w.join(timeout=5)
    _workers = []