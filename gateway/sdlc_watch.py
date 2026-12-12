"""Watcher event-driven para specs: dispara pipeline ao salvar .md na caixa de specs."""
import os
import time
import threading
from pathlib import Path

try:  # opcional: sem watchdog o Gateway sobe e o polling da esteira continua
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    WATCHDOG_OK = True
except ImportError:  # pragma: no cover - depende do ambiente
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
        
        # Valida e ensaia antes de criar cards
        try:
            pasta_app = Path(os.path.expanduser(self.caixa_path.parent.parent.parent))  # ~/App
            resultado = validar_e_ensaiar_spec(str(caminho), pasta_app)
            if not resultado["ok"]:
                audit.record("sdlc", "spec_rejeitada", app=self.app_name, target=caminho.name,
                           error=f"{resultado['fase']}: {resultado.get('erro', resultado)}")
                return
        except Exception as e:
            audit.record("sdlc", "validacao_erro", app=self.app_name, target=caminho.name, error=str(e))
            return
        
        # Spec válida: dispara callback (cria cards e processa)
        self.callback(self.app_name, str(caminho), self.jira)


def iniciar_watcher(app_name: str, caixa_path: Path):
    """Inicia watcher para a caixa de specs de uma app."""
    if not WATCHDOG_OK:
        raise RuntimeError("watchdog não instalado (instale ou use o polling da esteira)")
    jira = _jira()
    
    def callback(app, spec_path, jira):
        # Passa pela caixa (cria cards)
        from .sdlc_quebrar import criar_cards
        from .sdlc_parte import pedir
        criar = lambda a, e, c: criar_cards(a, e, c, jira, pedir)
        caixa_passar(jira, apps=[registry.get(app)], criar=criar)
        # Processa rodada imediatamente
        _rodada(jira)
    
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
    if os.environ.get("GATEWAY_SDLC_EVENT", "1") == "0":
        return []
    if _workers:
        return _workers
    
    observers = iniciar_todos_watchers()
    _workers = observers
    
    # Thread de keep-alive e métricas
    def keep_alive():
        while True:
            time.sleep(60)
            # Verifica se observers estão vivos
            for obs in observers:
                if not obs.is_alive():
                    audit.record("sdlc", "watcher_morto", status="erro")
    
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