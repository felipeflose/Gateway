"""Watcher puro Python para specs: detecta `.md` novos/editados na caixa e acorda a esteira em segundos."""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from . import audit, registry
from .sdlc_caixa import passar as caixa_passar

Observer = None


class FileSystemEventHandler:
    pass


WATCHDOG_OK = False

_stop_ev = threading.Event()
_workers: list[threading.Thread] = []
_mtimes_vistos: dict[str, float] = {}


def _pastas_caixa() -> list[tuple[dict, Path]]:
    out: list[tuple[dict, Path]] = []
    for app in registry.all_apps():
        m = app.get("manifest") or {}
        s = m.get("sdlc") or {}
        epico = m.get("jira_epic") or ""
        if not s.get("pasta") or not epico:
            continue
        caixa = Path(os.path.expanduser(s["pasta"])) / "docs" / "specs" / "esteira"
        out.append((app, caixa))
    return out


def varrer_caixas_uma_vez(*, jira_factory=None) -> int:
    """Verifica se algum `.md` em `docs/specs/esteira/` mudou; se sim, passa pela caixa e acorda o worker."""
    mudou = False
    for _, caixa in _pastas_caixa():
        if not caixa.is_dir():
            continue
        for md in sorted(caixa.glob("*.md")):
            try:
                mt = md.stat().st_mtime
            except OSError:
                continue
            chave = str(md)
            if _mtimes_vistos.get(chave) != mt:
                _mtimes_vistos[chave] = mt
                mudou = True
    if not mudou:
        return 0
    try:
        from . import sdlc_agente
        j = jira_factory() if jira_factory else sdlc_agente._jira()
        res = caixa_passar(j)
        criados = sum(len(r.get("cards") or []) for r in (res or []))
        if criados > 0:
            audit.record("sdlc", "watch_disparou", kind=str(criados))
            sdlc_agente.acordar()
        return criados
    except Exception as e:
        audit.record("sdlc", "watch_erro", status="erro", error=str(e)[:200])
        return 0


def start_event_worker(intervalo: float = 5.0):
    """Inicia watcher puro Python (polling leve de mtime a cada 5s) quando GATEWAY_SDLC_EVENT != '0'."""
    global _workers
    if os.environ.get("GATEWAY_SDLC_EVENT", "1") == "0":
        return []
    if _workers and any(t.is_alive() for t in _workers):
        return _workers
    _stop_ev.clear()

    # Inicializa snapshot atual sem disparar na subida (o polling da esteira já passa na caixa)
    for _, caixa in _pastas_caixa():
        if not caixa.is_dir():
            continue
        for md in sorted(caixa.glob("*.md")):
            try:
                _mtimes_vistos[str(md)] = md.stat().st_mtime
            except OSError:
                pass

    def _loop():
        while not _stop_ev.is_set():
            _stop_ev.wait(intervalo)
            if _stop_ev.is_set():
                break
            varrer_caixas_uma_vez()

    t = threading.Thread(target=_loop, name="sdlc-watch-poll", daemon=True)
    t.start()
    _workers = [t]
    return _workers


def stop_event_worker():
    """Para o watcher puro Python."""
    global _workers
    _stop_ev.set()
    for w in _workers:
        if w.is_alive():
            w.join(timeout=2)
    _workers = []
