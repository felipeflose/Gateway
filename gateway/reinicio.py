"""Reinício ocioso das apps (02/12/2026, Felipe: "você precisa dar as ferramentas para o gateway").

A app declara no manifesto como saber se está ociosa e como pausar; o Gateway faz a sequência:
  pausar (se declarado) → esperar ociosa (até `prazo_min`) → `launchctl kickstart -k` do `label` →
  esperar a `saude` responder 200 → retomar (sempre, mesmo se algo falhou no meio).

    "reinicio": {
      "label": "com.flose.falador",
      "ocioso": {"url": "http://127.0.0.1:8051/api/pipeline/status", "campo": "busy", "valor": false},
      "pausar": "http://127.0.0.1:8051/api/pipeline/pause",
      "retomar": "http://127.0.0.1:8051/api/pipeline/resume",
      "saude": "http://127.0.0.1:8051/api/pipeline/status",
      "prazo_min": 180
    }

Só endereços locais (127.0.0.1/localhost) e só um `label` que é processo da própria app.
Pedido: POST /v1/apps/{app}/restart-idle (admin); andamento: GET /v1/apps/{app}/reinicio.
Aviso no grupo admin só quando falha. O próprio Gateway reinicia por scripts/reiniciar_ocioso.py.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Optional
from urllib.parse import urlparse

import httpx

from . import audit, db, procs, registry

ESPERA_S = 15
SAUDE_PRAZO_S = 180
_http = httpx.Client(timeout=15)
_rodando: dict[str, threading.Thread] = {}
_lock = threading.Lock()


def _req(method: str, url: str, **kw) -> httpx.Response:
    return _http.request(method, url, **kw)


def _local(url: str) -> bool:
    try:
        u = urlparse(url)
    except ValueError:
        return False
    return u.scheme in ("http", "https") and u.hostname in ("127.0.0.1", "localhost")


def validar(m: dict) -> Optional[dict]:
    """Confere o bloco `reinicio` do manifesto (chamado pelo registry). Devolve o bloco ou None."""
    from .registry import ManifestError
    r = m.get("reinicio")
    if not r:
        return None
    if not isinstance(r, dict):
        raise ManifestError("'reinicio' precisa ser objeto")
    labels = {p.get("label") for p in m.get("processes") or [] if isinstance(p, dict)}
    if not r.get("label") or r["label"] not in labels:
        raise ManifestError("'reinicio.label' precisa ser o label de um dos 'processes' da app")
    oc = r.get("ocioso")
    if not isinstance(oc, dict) or not oc.get("url") or not oc.get("campo") or "valor" not in oc:
        raise ManifestError("'reinicio.ocioso' precisa de url, campo e valor")
    for nome, url in (("ocioso.url", oc["url"]), ("pausar", r.get("pausar")), ("retomar", r.get("retomar")),
                      ("saude", r.get("saude"))):
        if url and not _local(url):
            raise ManifestError(f"'reinicio.{nome}' só pode ser endereço local (127.0.0.1)")
    if r.get("pausar") and not r.get("retomar"):
        raise ManifestError("'reinicio.pausar' exige 'reinicio.retomar'")
    if not isinstance(r.get("prazo_min", 180), (int, float)) or r.get("prazo_min", 180) <= 0:
        raise ManifestError("'reinicio.prazo_min' precisa ser número positivo")
    return r


def _prazo_s(cfg: dict) -> float:
    return float(cfg.get("prazo_min", 180)) * 60


def _ociosa(cfg: dict) -> bool:
    oc = cfg["ocioso"]
    try:
        v: Any = _req("GET", oc["url"]).json()
        for parte in str(oc["campo"]).split("."):
            v = v.get(parte) if isinstance(v, dict) else None
        return v == oc["valor"]
    except Exception:  # noqa: BLE001
        return False


def _saudavel(cfg: dict) -> bool:
    url = cfg.get("saude") or cfg["ocioso"]["url"]
    fim = time.time() + SAUDE_PRAZO_S
    while True:
        try:
            if _req("GET", url).status_code == 200:
                return True
        except Exception:  # noqa: BLE001
            pass
        if time.time() >= fim:
            return False
        time.sleep(max(ESPERA_S, 1) if ESPERA_S else 0)


def _gravar(app: str, **estado) -> dict:
    atual = {**(db.kv_get(f"reinicio:{app}", {}) or {}), **estado}
    db.kv_set(f"reinicio:{app}", atual)
    return atual


def estado(app: str) -> dict:
    return db.kv_get(f"reinicio:{app}", {}) or {"estado": "nunca"}


def _executar(app: str, cfg: dict) -> dict:
    from . import whatsapp
    _gravar(app, estado="pausando", inicio=time.time(), fim=None, erro=None)
    pausou = False
    try:
        if cfg.get("pausar"):
            _gravar(app, pausou=True)        # gravado ANTES: se o Gateway cair no meio, quem liga retoma
            _req("POST", cfg["pausar"])
            pausou = True
        _gravar(app, estado="esperando_ociosa")
        fim = time.time() + _prazo_s(cfg)
        while not _ociosa(cfg):
            if time.time() >= fim:
                raise RuntimeError(f"não ficou ociosa em {int(_prazo_s(cfg) / 60)} min; não reiniciei")
            time.sleep(ESPERA_S)
        _gravar(app, estado="reiniciando")
        r = procs.job_restart(cfg["label"])
        if not r.get("ok"):
            raise RuntimeError(f"launchctl recusou: {r.get('output') or r.get('error')}")
        time.sleep(ESPERA_S)
        if not _saudavel(cfg):
            raise RuntimeError("reiniciou mas não respondeu à verificação de saúde")
        resultado = _gravar(app, estado="ok", fim=time.time())
        audit.record("procs", "app_restarted_idle", app=app, target=cfg["label"], direction="admin")
        return resultado
    except Exception as e:  # noqa: BLE001
        resultado = _gravar(app, estado="erro", fim=time.time(), erro=str(e)[:300])
        audit.record("procs", "app_restart_idle_failed", app=app, target=cfg.get("label"), direction="admin",
                     status="error", error=str(e)[:200])
        whatsapp.notify_admin(f"⚠️ Reinício da app *{app}* falhou: {e}", key=f"reinicio:{app}")
        return resultado
    finally:
        if pausou:
            _retomar(app, cfg)


def _despausada(cfg: dict) -> bool:
    """Confere no status da app que a pausa saiu (campo `pausado_campo`, padrão "paused"). Sem o campo, aceita o 200."""
    campo = cfg.get("pausado_campo", "paused")
    try:
        r = _req("GET", cfg.get("saude") or cfg["ocioso"]["url"])
        corpo = r.json() if r.status_code == 200 else None
    except Exception:  # noqa: BLE001
        return False
    return isinstance(corpo, dict) and corpo.get(campo) is not True


def _retomar(app: str, cfg: dict, tentativas: int = 5) -> bool:
    """Tira a pausa e confere que saiu (Falador, 03/12/2026: a esteira ficou 20 h pausada porque o retomar se perdeu).
    Só esquece o `pausou` quando confirmou; senão avisa o grupo admin e o próximo `retomar_pendentes` tenta de novo."""
    from . import whatsapp
    for _ in range(tentativas):
        try:
            _req("POST", cfg["retomar"])
        except Exception:  # noqa: BLE001
            pass
        if _despausada(cfg):
            _gravar(app, pausou=False)
            return True
        time.sleep(ESPERA_S)
    audit.record("procs", "app_resume_failed", app=app, target=cfg.get("retomar"), direction="admin", status="error",
                 error="a app continua pausada depois do retomar")
    whatsapp.notify_admin(f"⚠️ A app *{app}* continua pausada depois do reinício: o retomar não pegou.",
                          key=f"retomar:{app}")
    return False


def retomar_pendentes() -> list[str]:
    """Na partida do Gateway (e a cada volta do vigia): app que o reinício pausou e não retomou (o Gateway caiu no
    meio) volta a andar assim que responder. Não mexe em app com reinício em andamento."""
    feitas = []
    for a in registry.all_apps():
        cfg = (a.get("manifest") or {}).get("reinicio")
        nome = a.get("name")
        if not cfg or not cfg.get("retomar") or not estado(nome).get("pausou"):
            continue
        t = _rodando.get(nome)
        if t and t.is_alive():
            continue
        if _saudavel(cfg) and _retomar(nome, cfg):
            if estado(nome).get("estado") not in ("ok", "erro"):
                _gravar(nome, estado="erro", fim=time.time(), erro="o Gateway caiu no meio do reinício; pausa retirada")
            audit.record("procs", "app_resumed_after_crash", app=nome, target=cfg["label"], direction="admin")
            feitas.append(nome)
    return feitas


def reiniciar(app: str, esperar: bool = False) -> dict:
    """Pede o reinício ocioso da app. Em segundo plano, a menos que `esperar`."""
    a = registry.get(app)
    cfg = (a or {}).get("manifest", {}).get("reinicio")
    if not cfg:
        return {"estado": "erro", "erro": f"app '{app}' não declara 'reinicio' no manifesto"}
    from . import zeus_porta
    if not zeus_porta.pode(app, f"reiniciar app: {app}"):
        return {"estado": "erro", "erro": "o Zeus não autorizou o reinício"}
    with _lock:
        t = _rodando.get(app)
        if t and t.is_alive():
            return {**estado(app), "ja_em_andamento": True}
        if esperar:
            return _executar(app, cfg)
        t = threading.Thread(target=_executar, args=(app, cfg), daemon=True, name=f"reinicio-{app}")
        _rodando[app] = t
        t.start()
    return {"estado": "iniciado", "app": app}
