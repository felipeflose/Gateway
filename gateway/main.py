"""Gateway — núcleo HTTP. Rodar: .venv/bin/python -m gateway.main"""
from __future__ import annotations

import os

import logging
import threading
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import ai_queue, ariadne, audit, auth, catalog, config, db, disco, janela, jira, macmem, garimpo, model_cards, procs, provas_codigo, registry, reinicio, whatsapp
from .ai_queue import MAX_WAIT_S
from . import backup
from . import conversas
from . import dba

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("gateway")
from . import erros_log      # noqa: E402
erros_log.ligar()      # todo erro do log vai com o Caronte para o Tártaro
# cada chamada interna ao Ollama/OpenMetadata virava uma linha INFO (metade do gateway.log de 189 MB, 28/11/2026)
logging.getLogger("httpx").setLevel(logging.WARNING)

app = FastAPI(title="Gateway", version="1.0", docs_url="/docs", redoc_url=None)
PANEL = Path(__file__).with_name("panel.html")
STATIC = Path(__file__).with_name("static")
STATIC.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
from .sdlc_painel import router as _sdlc_router; app.include_router(_sdlc_router)
from .modelos_api import router as _api_router; app.include_router(_api_router)
from .controle import router as _controle_router; app.include_router(_controle_router)   # sala de controle: /controle
from .atlas_painel import router as _atlas_router; app.include_router(_atlas_router)
from .cerbero_painel import router as _cerbero_router; app.include_router(_cerbero_router)
from .odisseu_painel import router as _odisseu_router; app.include_router(_odisseu_router)
from .panteao_painel import router as _panteao_router; app.include_router(_panteao_router)
from .relacoes_painel import router as _relacoes_router; app.include_router(_relacoes_router)   # 🔗 relações entre os agentes
from .semideuses_painel import router as _semideuses_router; app.include_router(_semideuses_router)
from .resultado_painel import router as _resultado_router; app.include_router(_resultado_router)
from .olimpo_painel import router as _olimpo_router; app.include_router(_olimpo_router)
from .cura_painel import router as _cura_router; app.include_router(_cura_router)   # ⚕️ Templo de Asclépio
from .hercules_painel import router as _hercules_router; app.include_router(_hercules_router)   # 💪 Hércules
from .iris_painel import router as _iris_router; app.include_router(_iris_router)   # 🌈 Íris (Mensageira Externa)
from .zeus_painel import router as _zeus_router; app.include_router(_zeus_router)   # ⚡ Zeus (pedido de prioridade)
from .tartaro_painel import router as _tartaro_router; app.include_router(_tartaro_router)
from .linceu_painel import router as _linceu_router; app.include_router(_linceu_router)   # 🔦 Linceu (caça aos bugs): /linceu
STARTED = time.time()


def _q() -> ai_queue.AIQueue:
    return ai_queue.get_queue()


@app.middleware("http")
async def _so_a_prod_age_no_mac(request: Request, call_next):
    """No QA e no dev o painel abre com dados reais: botão que mata processo ou apaga arquivo é recusado."""
    import os
    from . import ambiente
    if not ambiente.efeitos_externos(os.environ) and ambiente.mexe_na_maquina(request.method, request.url.path):
        from fastapi.responses import JSONResponse
        nome = ambiente.ambiente(os.environ).upper()
        return JSONResponse({"error": f"{nome} não age no Mac nem no Jira: use a prod (porta 3050)."}, status_code=403)
    return await call_next(request)


def _app_da_req_http(request: Request) -> Optional[str]:
    """Identifica o dono da requisição HTTP (moeda 1 do Caronte); sem token válido retorna None."""
    tok = auth._bearer(request.headers.get("authorization"))
    quem = registry.app_for_token(tok)
    if quem:
        return quem.get("name")
    if auth.is_admin_token(tok or request.cookies.get("gw_admin", "")):
        return "gateway"
    interno = request.headers.get("x-internal-token") or ""
    if config.INTERNAL_TOKEN and interno:
        import hmac
        if hmac.compare_digest(interno, config.INTERNAL_TOKEN):
            return "gateway"
    return None


@app.middleware("http")
async def _audit_http_middleware(request: Request, call_next):
    """Log central global: registra toda mutação (POST/PUT/PATCH/DELETE) e todo erro HTTP (>= 400)."""
    path = request.url.path
    method = request.method.upper()
    t0 = time.time()
    pular = path in ("/", "/health", "/v1/audit", "/v1/audit/log") or path.startswith("/static/")
    try:
        resp = await call_next(request)
        code = int(resp.status_code)
    except Exception as exc:
        ms = int((time.time() - t0) * 1000)
        if not pular:
            try:
                audit.record("http", f"{method} {path[:100]}", app=_app_da_req_http(request),
                             target=path[:120], kind="500",
                             status="error", error=str(exc)[:240], latency_ms=ms)
            except Exception:
                pass
        raise
    if not pular and (method in ("POST", "PUT", "PATCH", "DELETE") or code >= 400):
        ms = int((time.time() - t0) * 1000)
        if code in (401, 403):
            st = "denied"
        elif code == 503 and path.startswith("/v1/catalog/"):
            from . import mnemosine
            st = "warn" if mnemosine.desligado_de_proposito() else "error"
        elif code >= 400:
            st = "error"
        else:
            st = "ok"
        try:
            # no erro, guarda quem pediu (moeda 1 do Caronte); sem token válido fica sem dono
            app_nome = _app_da_req_http(request) if code >= 400 else None
            audit.record("http", f"{method} {path[:100]}", target=path[:120], kind=str(code),
                         app=app_nome,
                         status=st, error=(f"HTTP {code}" if code >= 400 else None), latency_ms=ms)
        except Exception:
            pass
    return resp


@app.exception_handler(ai_queue.QueueDenied)
async def _denied(_: Request, exc: ai_queue.QueueDenied):
    return JSONResponse({"ok": False, "error": str(exc)}, status_code=403)


@app.exception_handler(registry.ManifestError)
async def _bad_manifest(_: Request, exc: registry.ManifestError):
    return JSONResponse({"ok": False, "error": f"manifesto inválido: {exc}"}, status_code=422)


# ======================= geral =======================

@app.get("/health")
async def health():
    return {"ok": True, "uptime_s": int(time.time() - STARTED)}


@app.get("/", response_class=HTMLResponse)
def panel():
    return HTMLResponse(PANEL.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


@app.get("/constelacao")
def constelacao_page():
    return RedirectResponse("/#constelacao")


@app.get("/v1/me")
def me(a: dict = Depends(auth.require_app)):
    return {"name": a["name"], "status": a["status"], "manifest": a.get("manifest"), "admin": bool(a.get("admin"))}


@app.get("/v1/overview")
def overview(_: str = Depends(auth.require_admin)):
    apps = []
    for a in registry.all_apps():
        h = procs.app_health(a)
        apps.append({"name": a["name"], "status": a["status"], "description": a["manifest"].get("description"),
                     "owner": a["manifest"].get("owner"), "running": h["running"], "processes": h["items"],
                     "catalog_synced": a["catalog_synced"], "catalog_error": a["catalog_error"],
                     "ai": a["manifest"].get("ai"), "whatsapp": a["manifest"].get("whatsapp"),
                     "default_target": whatsapp.default_target(a["name"]),
                     "jira_epic": a["manifest"].get("jira_epic")})
    alerts = []
    q = _q().status()
    wa = whatsapp.sidecar_status()
    om_ok, om_ver = catalog.om().healthy()
    if not wa.get("connected"):
        alerts.append(f"WhatsApp: {wa.get('status')} {wa.get('last_error') or ''}".strip())
    if not q["ollama_online"]:
        alerts.append("Ollama fora do ar")
    if q["stuck"]:
        alerts.append("Fila de IA sem progresso há mais de 10 min")
    if not om_ok:
        alerts.append(f"OpenMetadata fora do ar ({om_ver})")
    mem = q["memoria"]
    if mem["nivel"] >= macmem.CRITICO:
        alerts.append(f"Memória do Mac CRÍTICA: {mem['livre_gb']} GB livres, swap {mem['swap_gb']} GB")
    dead = db.one("SELECT COUNT(*) n FROM webhook_queue WHERE status='dead'")["n"]
    if dead:
        alerts.append(f"{dead} webhook(s) mortos")
    if not whatsapp.admin_group():
        alerts.append("Grupo admin do WhatsApp ainda não configurado")
    for a in apps:
        if a["running"] is False and a["status"] == "active":
            alerts.append(f"App '{a['name']}' está parada")
        if not a["catalog_synced"]:
            alerts.append(f"App '{a['name']}' não sincronizada no catálogo: {a['catalog_error'] or 'pendente'}")
    return {"apps": apps, "ai": {k: q[k] for k in ("paused", "vram_frozen", "ollama_online", "waiting", "active",
                                                  "stuck")},
            "whatsapp": {k: wa.get(k) for k in ("connected", "status", "user_name", "self_jid", "last_error")},
            "admin_group": whatsapp.admin_group(), "catalog": {"online": om_ok, "version": om_ver},
            "memoria": mem, "alerts": alerts, "uptime_s": int(time.time() - STARTED)}


# ======================= registro de apps =======================

@app.post("/v1/apps/register")
def register_app(manifest: dict = Body(...), rotate_token: bool = False, _: str = Depends(auth.require_admin)):
    a, token = registry.register(manifest, rotate_token=rotate_token)
    ok, err = catalog.sync_app(a)
    return {"ok": True, "app": registry.get(a["name"]), "token": token, "catalog_synced": ok, "catalog_error": err or None,
            "note": "guarde o token: ele não é mostrado de novo" if token else "token mantido"}


@app.get("/v1/apps")
def list_apps(_: str = Depends(auth.require_admin)):
    return {"apps": registry.all_apps()}


@app.get("/v1/apps/{name}")
def get_app(name: str, _: str = Depends(auth.require_admin)):
    a = registry.get(name)
    if not a:
        raise HTTPException(404, "app não registrada")
    return {**a, "health": procs.app_health(a), "default_target": whatsapp.default_target(name)}


@app.get("/v1/apps/{name}/logs")
def app_logs(name: str, lines: int = 200, _: str = Depends(auth.require_admin)):
    r = procs.app_logs(name, lines)
    if not r.get("ok"):
        raise HTTPException(404, r.get("error"))
    return r


@app.get("/v1/apps/{name}/reinicio")
def app_reinicio(name: str, _: str = Depends(auth.require_admin)):
    return reinicio.estado(name)


@app.post("/v1/apps/{name}/{action}")
def app_action(name: str, action: str, _: str = Depends(auth.require_admin)):
    if not registry.get(name):
        raise HTTPException(404, "app não registrada")
    if action == "block":
        registry.set_status(name, "blocked")
        n = _q().cancel_app(name)
        return {"ok": True, "cancelled_ai_tasks": n}
    if action == "unblock":
        registry.set_status(name, "active")
        return {"ok": True}
    if action == "stop":
        r = procs.app_stop(name)
        return r
    if action == "start":
        r = procs.app_start(name)
        return r
    if action == "restart":
        procs.app_stop(name)
        return procs.app_start(name)
    if action == "restart-idle":      # pausa, espera ociosa, reinicia, confere e retoma (gateway/reinicio.py)
        return reinicio.reiniciar(name)
    if action == "rotate-token":
        return {"ok": True, "token": registry.rotate(name)}
    if action == "sync-catalog":
        ok, err = catalog.sync_app(registry.get(name))
        return {"ok": ok, "error": err or None}
    raise HTTPException(400, f"ação desconhecida: {action}")


@app.delete("/v1/apps/{name}")
def delete_app(name: str, hard: bool = False, _: str = Depends(auth.require_admin)):
    """Remove a app do registro e o PipelineService gw_<app> do catálogo (soft delete; hard=true apaga de vez)."""
    if not registry.get(name):
        raise HTTPException(404, "app não registrada")
    _q().cancel_app(name)
    r = catalog.om().request("DELETE", f"/services/pipelineServices/name/gw_{name}",
                             params={"recursive": "true", "hardDelete": "true" if hard else "false"})
    registry.delete(name)
    return {"ok": True, "catalog_removed": r.status_code in (200, 404)}


# ======================= fila de IA =======================

def _ai_submit(a: dict, kind: str, body: dict) -> Any:
    ref = body.get("client_ref")
    prev = audit.idem_get(a["name"], f"ai:{ref}") if ref else None
    if prev is not None:
        if prev.get("pendente"):                      # pedido igual já está na fila: devolve o mesmo, não duplica
            t = _q().get(prev["task_id"]) or _q().carregar(prev["task_id"])
            if t and t.status == "completed" and t.result is not None:
                return {**_result_payload(t, t.result), "duplicate": True}
            if t and t.status in ("queued", "running"):
                return {"ok": True, "task_id": t.task_id, "status": t.status, "priority": t.priority,
                        "duplicate": True}
        else:
            return {**prev, "duplicate": True}
    if kind == "transcribe":
        fp = body.get("file_path")
        if not isinstance(fp, str) or not fp:
            raise HTTPException(400, "'file_path' obrigatório (áudio ou vídeo neste Mac)")
        roots = ["/"] if a.get("admin") else (a["manifest"].get("whatsapp", {}).get("file_roots") or [])
        if not whatsapp._realpath_ok(fp, roots):
            raise HTTPException(403, "arquivo fora de whatsapp.file_roots da app")
        if not Path(fp).is_file():
            raise HTTPException(400, "arquivo não encontrado")
        payload = {"file_path": str(Path(fp).resolve()), "language": body.get("language")}
    elif kind == "embed":
        texts = body.get("input")
        if isinstance(texts, str):
            texts = [texts]
        if not isinstance(texts, list) or not texts:
            raise HTTPException(400, "'input' precisa ser texto ou lista de textos")
        payload = {"input": texts}
    elif kind == "chat":
        if not isinstance(body.get("messages"), list):
            raise HTTPException(400, "'messages' obrigatório")
        payload = {k: body[k] for k in ("messages", "format", "options", "tools", "think") if k in body}
    else:
        if not isinstance(body.get("prompt"), str):
            raise HTTPException(400, "'prompt' obrigatório")
        payload = {k: body[k] for k in ("prompt", "system", "format", "options", "images", "think", "raw",
                                        "template", "suffix") if k in body}
        if body.get("temperature") is not None:
            payload.setdefault("options", {})["temperature"] = body["temperature"]
        if body.get("num_ctx"):
            payload.setdefault("options", {})["num_ctx"] = body["num_ctx"]
    modelo_req = str(body.get("model") or "").strip()
    if kind in ("generate", "chat") and modelo_req.lower() in ("", "auto", "prometeu"):
        from . import prometeu
        permitidos = ((a.get("manifest") or {}).get("ai") or {}).get("models") or None
        esc = prometeu.escolher_arma_para_tarefa(
            body.get("funcao") or body.get("task_type"),
            categoria=body.get("category") or body.get("acao"),
            tem_imagens=bool(payload.get("images")),
            modelos_permitidos=permitidos,
        )
        modelo_req = esc["model"]
        opts = payload.setdefault("options", {})
        if opts.get("num_ctx"):
            opts["num_ctx"] = min(int(opts["num_ctx"]), int(esc["num_ctx"]))
        else:
            opts["num_ctx"] = esc["num_ctx"]
        opts.setdefault("temperature", esc["temperature"])
    if not a.get("admin"):
        from . import zeus_porta
        zeus_porta.passa(a["name"], body.get("category"), body.get("acao"))
    t = _q().submit(a, kind=kind, model=modelo_req, payload=payload, category=body.get("category"),
                    title=body.get("title", ""), priority=body.get("priority"),
                    auto_lifecycle=bool(body.get("auto_lifecycle")), caller=body.get("caller"),
                    acao=body.get("acao"))
    if body.get("wait") is False:
        if ref:
            audit.idem_put(a["name"], f"ai:{ref}", {"task_id": t.task_id, "pendente": True})
        return {"ok": True, "task_id": t.task_id, "status": t.status, "priority": t.priority}
    try:
        result = _q().wait(t, float(body.get("timeout", 600)))
    except ai_queue.FutTimeout:
        return JSONResponse({"ok": False, "task_id": t.task_id, "status": t.status,
                             "error": "tempo esgotado; a tarefa continua na fila (consulte /v1/ai/tasks/{id})"},
                            status_code=504)
    except ai_queue.MemoriaInsuficienteTotal as e:
        return JSONResponse({
            "ok": False, "error": "memória total insuficiente",
            "reservas_gb": e.reservas_gb, "precisa_gb": e.precisa_gb, "total_gb": e.total_gb,
            "retry_after": 60
        }, status_code=429)
    except Exception as e:  # noqa: BLE001
        # Se a task falhou por timeout de memória, devolve 504
        if t.status == "failed" and t.error and "timeout esperando memória" in t.error:
            return JSONResponse({"ok": False, "task_id": t.task_id, "status": t.status,
                                 "error": t.error, "retry_after": MAX_WAIT_S},
                                status_code=504)
        return JSONResponse({"ok": False, "task_id": t.task_id, "status": t.status, "error": str(e)},
                            status_code=502)
    out = _result_payload(t, result)
    if ref:
        audit.idem_put(a["name"], f"ai:{ref}", out)
    return out


def _result_payload(t: ai_queue.Task, result: Any) -> dict:
    out = {"ok": True, "task_id": t.task_id, "model": t.model, "priority": t.priority,
           "duration_s": t.public()["duration_s"], "num_ctx": t.meta.get("num_ctx")}
    if t.kind == "transcribe":
        out.update({"text": (result or {}).get("text", ""), "language": (result or {}).get("language"),
                    "segments": (result or {}).get("segments", [])})
    elif t.kind == "embed":
        out["embeddings"] = result
    elif t.kind == "chat":
        out["message"] = (result or {}).get("message")
        out["raw"] = {k: v for k, v in (result or {}).items() if k != "message"}
    else:
        out["response"] = (result or {}).get("response", "")
        out["raw"] = {k: v for k, v in (result or {}).items() if k not in ("response", "context")}
    return out


@app.post("/v1/ai/generate")
def ai_generate(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _ai_submit(a, "generate", body)


@app.post("/v1/ai/chat")
def ai_chat(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _ai_submit(a, "chat", body)


@app.post("/v1/ai/transcribe")
def ai_transcribe(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    """Áudio/vídeo local → texto com Whisper (MLX) pela fila. Modelo: whisper-large-v3-turbo | whisper-small."""
    body.setdefault("model", "whisper-large-v3-turbo")
    return _ai_submit(a, "transcribe", body)


@app.post("/v1/ai/embed")
def ai_embed(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _ai_submit(a, "embed", body)


@app.get("/v1/ai/tasks/{task_id}")
def ai_task(task_id: str, a: dict = Depends(auth.require_app)):
    t = _q().get(task_id) or _q().carregar(task_id)      # memória ou banco (o banco guarda pedido e resultado)
    if not t or (not a.get("admin") and t.app != a["name"]):
        raise HTTPException(404, "tarefa não encontrada")
    res = t.public()
    if t.status == "completed" and t.result is not None:
        res.update(_result_payload(t, t.result))
    return res


@app.delete("/v1/ai/tasks/{task_id}")
def ai_cancel(task_id: str, a: dict = Depends(auth.require_app)):
    return {"ok": _q().cancel(task_id, by_app=a["name"])}


@app.get("/v1/ai/status")
def ai_status(a: dict = Depends(auth.require_app)):
    st = _q().status()
    if not a.get("admin"):
        st["queue"] = [t for t in st["queue"] if t["app"] == a["name"]]
    return st


@app.get("/v1/mem/estado")
def mem_estado(a: dict = Depends(auth.require_app)):
    """Métrica de memória: livre_gb, reservado_gb, modelos_carregados[], fila_bloqueada."""
    return _q().mem_estado()


@app.get("/v1/ai/ao-vivo")
def ai_ao_vivo(_: str = Depends(auth.require_admin)):
    """O que o modelo está gerando agora (fim do texto, só em memória). Só admin; nada é gravado."""
    return {"ao_vivo": _q().ao_vivo()}


@app.get("/v1/ai/models")
def ai_models(_: dict = Depends(auth.require_app)):
    q = _q()
    return {"installed": q.installed_models(), "loaded": q.loaded_models(), "pins": q.pins()}


# ---------- ficha técnica dos modelos (docs/PROPOSTA_FICHA_TECNICA_MODELOS.md) ----------
@app.get("/v1/ai/nao-rodam")
def ai_nao_rodam(_: dict = Depends(auth.require_app)):
    """Modelos que não rodam neste Mac (e por quê). As apps só devem pedir ou escolher modelos fora desta lista."""
    q = _q()
    return {"ollama": ai_queue._ollama_versao(q._http, q.ollama_url),
            "modelos": {m: {"motivo": x["motivo"], "desde": x["ts"], "precisa_ollama_novo": x["precisa_ollama_novo"]}
                        for m, x in ai_queue.nao_rodam(ai_queue._ollama_versao(q._http, q.ollama_url)).items()}}


@app.get("/v1/ai/fichas")
def ai_fichas(aptidao: Optional[str] = None, tipo: Optional[str] = None, max_ram_gb: Optional[float] = None,
              family_not: Optional[str] = None, _: dict = Depends(auth.require_app)):
    return {"fichas": model_cards.list_cards(aptidao, tipo, max_ram_gb, family_not),
            "medindo": model_cards.running(), "pendentes": model_cards.pending(_q()),
            "versao_bateria": model_cards.BATTERY_VERSION}


@app.post("/v1/ai/fichas/medir")
def ai_fichas_medir(body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    """{"model": "x"} mede um; {"pendentes": true} mede os instalados sem ficha atual. Roda em segundo plano."""
    if body.get("pendentes"):
        models = model_cards.pending(_q())
    elif body.get("model"):
        if not model_cards._resolve(body["model"], model_cards._installed(_q())):
            raise HTTPException(404, f"modelo '{body['model']}' não está instalado")
        models = [body["model"]]
    else:
        raise HTTPException(400, "mande 'model' ou 'pendentes': true")
    return {"ok": True, "medindo": model_cards.measure_in_background(models, _q())}


# ---------- prova de código por qualidade (gateway/provas_codigo.py) ----------
@app.post("/v1/ai/provas-codigo/rodar")
def ai_provas_codigo_rodar(body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    """{"todos": true} mede todos os modelos de código/texto com ficha liberada; {"models": [...]} só esses."""
    models = provas_codigo.candidatos(_q()) if body.get("todos") or not body.get("models") else list(body["models"])
    return {"ok": True, "medindo": provas_codigo.rodar_em_segundo_plano(models, _q()), "qualidades": provas_codigo.QUALIDADES}


@app.get("/v1/ai/provas-codigo")
def ai_provas_codigo(_: dict = Depends(auth.require_app)):
    return {"placar": provas_codigo.placar(), "rodando": provas_codigo.rodando(),
            "qualidades": provas_codigo.QUALIDADES, "versao": provas_codigo.VERSAO}


@app.post("/v1/ai/garimpo/{acao}")
def ai_garimpo(acao: str, _: str = Depends(auth.require_admin)):
    """descobrir (lê a biblioteca do Ollama, em segundo plano) · ligar (avalia um por vez) · desligar."""
    if acao == "descobrir":
        threading.Thread(target=garimpo.descobrir, daemon=True, name="garimpo-descobrir").start()
        return {"ok": True, "descobrindo": True}
    if acao == "ligar":
        return {"ok": True, "ligou": garimpo.ligar()}
    if acao == "desligar":
        garimpo.desligar()
        return {"ok": True}
    raise HTTPException(400, "use descobrir, ligar ou desligar")


@app.get("/v1/ai/garimpo")
def ai_garimpo_status(_: dict = Depends(auth.require_app)):
    return garimpo.resumo()


@app.post("/v1/ai/provas-codigo/esteiras/rodar")
def ai_provas_esteiras_rodar(body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    """{"combos": [["escritor", "corretor"], ...]} ou vazio: os 2 melhores escritores × os 2 melhores corretores."""
    combos = [tuple(c) for c in body.get("combos") or []] or provas_codigo.combos_sugeridos(int(body.get("n", 2)))
    return {"ok": True, "medindo": provas_codigo.rodar_esteiras_em_segundo_plano(combos, _q())}


@app.get("/v1/ai/provas-codigo/esteiras")
def ai_provas_esteiras(_: dict = Depends(auth.require_app)):
    return {"placar": provas_codigo.placar_esteiras(), "rodando": provas_codigo.rodando()}


@app.get("/v1/ai/provas-codigo/esteiras/melhor")
def ai_provas_esteiras_melhor(entre: Optional[str] = None, _: dict = Depends(auth.require_app)):
    m = provas_codigo.melhor_esteira([x for x in (entre or "").split(",") if x] or None)
    if not m:
        raise HTTPException(404, "nenhuma esteira medida com acertos")
    return {k: m[k] for k in ("combo", "escritor", "corretor", "acertos", "total", "segundos")}


@app.get("/v1/ai/provas-codigo/melhor")
def ai_provas_codigo_melhor(qualidade: str, max_ram_gb: Optional[float] = None, entre: Optional[str] = None,
                            _: dict = Depends(auth.require_app)):
    """O melhor modelo numa qualidade — para a app montar a esteira (cada etapa com o seu modelo)."""
    try:
        m = provas_codigo.melhor(qualidade, max_ram_gb, [x for x in (entre or "").split(",") if x] or None)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not m:
        raise HTTPException(404, f"nenhum modelo medido com nota em '{qualidade}'")
    return m


@app.get("/v1/ai/fichas/{model:path}")
def ai_ficha(model: str, _: dict = Depends(auth.require_app)):
    card = model_cards.get(model)
    if not card:
        raise HTTPException(404, "modelo sem ficha técnica")
    return card


@app.get("/v1/ai/metrics")
def ai_metrics(hours: float = 24, a: dict = Depends(auth.require_app)):
    m = _q().metrics(hours * 3600)
    if not a.get("admin"):
        m = {k: [r for r in v if r.get("app") in (None, a["name"])] for k, v in m.items()}
    return m


@app.get("/v1/ai/history")
def ai_history(limit: int = 50, a: dict = Depends(auth.require_app)):
    return {"tasks": _q().history(limit, None if a.get("admin") else a["name"])}


@app.post("/v1/ai/permit")
def ai_permit(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _q().permit(a, body.get("provider", ""), body.get("model", ""), body.get("reason", ""))


@app.post("/v1/ai/usage")
def ai_usage(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    ok = _q().usage(a, body.get("permit_id", ""), int(body.get("input_tokens") or 0),
                    int(body.get("output_tokens") or 0), float(body.get("cost_usd") or 0), body.get("status", "ok"))
    return {"ok": ok}


@app.get("/v1/ai/pins")
def ai_pins(_: dict = Depends(auth.require_app)):
    return {"pins": _q().pins()}


@app.post("/v1/ai/pins")
def ai_pin(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    _q().pin(a["name"], body["model"], body.get("reason", ""))
    return {"ok": True}


@app.delete("/v1/ai/pins/{model:path}")
def ai_unpin(model: str, a: dict = Depends(auth.require_app)):
    _q().unpin(a["name"], model)
    return {"ok": True}


def require_queue_control(a: dict = Depends(auth.require_app)) -> dict:
    """Admin, ou app com ai.can_control_queue no manifesto (ex.: o painel do Falador pausa/congela a fila)."""
    if a.get("admin") or a["manifest"].get("ai", {}).get("can_control_queue"):
        return a
    raise HTTPException(403, "a app não tem ai.can_control_queue")


@app.post("/v1/mem/lease")
def mem_lease(body: dict = Body(default={}), a: dict = Depends(auth.require_app)):
    """Antes de rodar algo pesado fora da fila (lip-sync, render): a fila termina a tarefa atual, ejeta os modelos e
    não carrega modelo que não cabe até o DELETE (ou o ttl). Pode demorar até 15 min (espera a tarefa atual)."""
    return _q().reservar_memoria(a.get("name") or "admin", float(body.get("gb") or 8), str(body.get("label") or ""),
                                 float(body.get("ttl_s") or 1800))


@app.post("/v1/ai/models/reserva")
def modelo_reserva(body: dict = Body(default={}), a: dict = Depends(auth.require_app)):
    """Segura um modelo no disco por até 15 min (renovável) para um laço com intervalos sem tarefa na fila."""
    if not body.get("model"):
        raise HTTPException(400, "falta o model")
    return disco.reservar_modelo(a.get("name") or "admin", str(body["model"]), float(body.get("ttl_s") or 900),
                                 str(body.get("motivo") or ""))


@app.post("/v1/ai/models/reserva/{rid}/renovar")
def modelo_reserva_renovar(rid: str, body: dict = Body(default={}), a: dict = Depends(auth.require_app)):
    return disco.renovar_reserva(rid, a.get("name") or "admin", float(body.get("ttl_s") or 900))


@app.delete("/v1/ai/models/reserva/{rid}")
def modelo_reserva_fim(rid: str, a: dict = Depends(auth.require_app)):
    return {"ok": disco.liberar_reserva(rid, a.get("name") or "admin")}


@app.delete("/v1/mem/lease/{rid}")
def mem_lease_end(rid: str, _: dict = Depends(auth.require_app)):
    return {"ok": _q().liberar_memoria(rid)}


@app.post("/v1/disk/ensure")
def disk_ensure(body: dict = Body(default={}), a: dict = Depends(auth.require_app)):
    """A app vai precisar de `gb` GB (ex.: baixar um modelo): o Gateway abre espaço antes de ela desistir."""
    gb = max(0.0, min(float(body.get("gb") or 0), 40.0))
    motivo = f"{a.get('name') or 'admin'}: {str(body.get('motivo') or '')[:120]}"
    return disco.garantir_download(gb, _q(), motivo=motivo)


@app.get("/v1/disk")
def disk_status(_: dict = Depends(auth.require_app)):
    return {"livre_gb": round(disco.livre_gb(), 1), "reserva_gb": disco.RESERVA_GB, "alvo_gb": disco.ALVO_GB,
            "drive": bool(disco.drive_raiz())}


@app.get("/v1/admin/disco")
def disco_retrato(_: str = Depends(auth.require_admin)):
    """Agente do disco: livre/reserva, quem ocupa, cada modelo com a ordem de saída ou o motivo de ficar."""
    return disco.retrato(_q())


@app.post("/v1/admin/disco/guardar")
def disco_guardar(body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    """Guarda a pasta no Drive (compacta, confere, apaga do Mac). Demora: roda em segundo plano; o painel acompanha."""
    pasta = str(body.get("pasta") or "").strip()
    if not pasta:
        raise HTTPException(400, "falta a pasta")
    threading.Thread(target=disco.guardar_no_drive, args=(pasta,), daemon=True, name="gateway-guardar").start()
    return {"ok": True, "pasta": pasta}


@app.post("/v1/admin/disco/trazer/{gid}")
def disco_trazer(gid: str, _: str = Depends(auth.require_admin)):
    return disco.trazer_do_drive(gid)


@app.post("/v1/admin/disco/varrer")
def disco_varrer(_: str = Depends(auth.require_admin)):
    r = disco.varrer_pastas()
    threading.Thread(target=disco.procurar_oportunidades, daemon=True, name="gateway-oportunidades").start()
    return r


@app.post("/v1/admin/disco/oportunidades/{oid}/{acao}")
def disco_oportunidade(oid: str, acao: str, _: str = Depends(auth.require_admin)):
    """Botão da aba Disco: apagar ou guardar no Drive um item que o agente achou."""
    return disco.acao_oportunidade(oid, acao)


@app.post("/v1/ai/admin/{action}")
def ai_admin(action: str, body: dict = Body(default={}), who: dict = Depends(require_queue_control)):
    q = _q()
    if not who.get("admin"):
        audit.record("ai", f"control_{action}", app=who["name"], direction="admin")
        if action in ("exclusive-ollama", "evict-after-task", "category-priorities"):
            raise HTTPException(403, "só o admin muda a configuração da fila")
    if action == "pause":
        q.pause(close_ollama=bool(body.get("close_ollama")))
        return {"ok": True}
    if action == "resume":
        q.resume()
        return {"ok": True}
    if action == "freeze":
        return {"ok": True, "evicted": q.freeze_vram()}
    if action == "unfreeze":
        q.unfreeze_vram()
        return {"ok": True}
    if action == "evict":
        return {"ok": q.evict(body["model"]) if body.get("model") else bool(q.evict_all())}
    if action == "clear":
        return {"ok": True, "cancelled": q.clear()}
    if action == "cancel":
        return {"ok": q.cancel(body["task_id"])}
    if action == "priority":
        return {"ok": q.reprioritize(body["task_id"], int(body["priority"]))}
    if action == "category-priorities":
        return {"ok": True, "priorities": q.set_category_priorities(body.get("priorities") or {})}
    if action == "pull":
        ok, why = q.pull(body["model"])
        return {"ok": ok, "error": why or None}
    if action == "delete-model":
        ok, why = q.delete_model(body["model"], app=None if who.get("admin") else who["name"])
        return {"ok": ok, "error": why or None}
    if action == "exclusive-ollama":
        q.exclusive_ollama = bool(body.get("enabled", True))
        db.kv_set("ai_exclusive_ollama", q.exclusive_ollama)
        return {"ok": True, "exclusive_ollama": q.exclusive_ollama}
    if action == "evict-after-task":
        q.evict_after_task = bool(body.get("enabled", True))
        db.kv_set("ai_evict_after_task", q.evict_after_task)
        return {"ok": True, "evict_after_task": q.evict_after_task}
    raise HTTPException(400, f"ação desconhecida: {action}")


# ======================= catálogo =======================

@app.get("/v1/catalog/overview")
def catalog_overview(_: dict = Depends(auth.require_app)):
    return catalog.overview()


@app.get("/v1/catalog/search")
def catalog_search(q: str = "*", index: str = "all", size: int = 20, _: dict = Depends(auth.require_app)):
    return {"results": catalog.search(q, index, size)}


@app.post("/v1/catalog/sync")
def catalog_sync(a: dict = Depends(auth.require_app)):
    if a.get("admin"):
        res = {x["name"]: catalog.sync_app(x)[0] for x in registry.all_apps()}
        return {"ok": all(res.values()), "apps": res}
    ok, err = catalog.sync_app(registry.get(a["name"]))
    return {"ok": ok, "error": err or None}


@app.post("/v1/catalog/tables")
def catalog_table(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    ok, err = catalog.register_table(a, service=body["service"], database=body["database"], schema=body["schema"],
                                     table=body["table"], service_type=body.get("service_type", "Postgres"))
    if not ok:
        raise HTTPException(403 if "pertence" in err else 502, err)
    return {"ok": True}


@app.post("/v1/catalog/lineage")
def catalog_lineage(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    ok, err = catalog.add_lineage(a, body["from_fqn"], body.get("from_type", "table"), body["to_fqn"],
                                  body.get("to_type", "table"), body.get("description", ""), body.get("pipeline_fqn"))
    if not ok:
        raise HTTPException(400, err)
    return {"ok": True}


@app.api_route("/v1/catalog/om/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def catalog_proxy(path: str, request: Request, a: dict = Depends(auth.require_app)):
    body = await request.body()
    import anyio
    code, content, ctype = await anyio.to_thread.run_sync(
        lambda: catalog.proxy(a, request.method, path, list(request.query_params.multi_items()), body))
    return Response(content=content, status_code=code, media_type=ctype.split(";")[0])


# ======================= WhatsApp (API v1 para apps) =======================

def _wa_send(a: dict, kind: str, body: dict) -> Any:
    code, data = whatsapp.enviar(a, kind, body)     # {"fila": true} guarda o envio se o WhatsApp estiver fora
    return JSONResponse(data, status_code=code)


@app.get("/v1/whatsapp/outbox")
def wa_outbox(_: str = Depends(auth.require_admin)):
    return whatsapp.outbox_resumo()


@app.get("/v1/whatsapp/status")
def wa_status(a: dict = Depends(auth.require_app)):
    st = whatsapp.sidecar_status()
    if not a.get("admin"):
        st.pop("qr_data_url", None)
    st["admin_group"] = whatsapp.admin_group() if a.get("admin") else None
    return st


@app.get("/v1/whatsapp/groups")
def wa_groups(refresh: bool = False, a: dict = Depends(auth.require_app)):
    r = whatsapp.sidecar("GET", "/internal/groups", params={"refresh": "1" if refresh else "0"}, timeout=30)
    data = r.json()
    if not a.get("admin"):
        wa = a["manifest"].get("whatsapp", {})
        allowed = set(wa.get("send_to", [])) | set(wa.get("receive_from", []))
        if "*" not in allowed:
            data["groups"] = [g for g in data.get("groups", []) if g["id"] in allowed]
    else:
        apps = registry.all_apps()
        for g in data.get("groups", []):
            g["send"] = [x["name"] for x in apps if g["id"] in x["manifest"].get("whatsapp", {}).get("send_to", [])]
            g["receive"] = [x["name"] for x in apps if g["id"] in x["manifest"].get("whatsapp", {}).get("receive_from", [])]
            g["admin"] = g["id"] == whatsapp.admin_group()
    return data


@app.post("/v1/whatsapp/send-text")
def wa_send_text(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _wa_send(a, "text", body)


@app.post("/v1/whatsapp/send-video")
def wa_send_video(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _wa_send(a, "video", body)


@app.post("/v1/whatsapp/send-document")
def wa_send_doc(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _wa_send(a, "document", body)


@app.post("/v1/jira/issues")
def jira_issues(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    """Cria cards no Jira em nome da app (permissão em manifest.jira; auditado). Ver gateway/jira.py."""
    ref = body.get("client_ref")
    prev = audit.idem_get(a["name"], f"jira:{ref}") if ref else None
    if prev is not None:
        return {**prev, "duplicate": True}
    try:
        out = jira.criar(a, body.get("cards"))
    except jira.JiraError as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=e.status)
    if ref:
        audit.idem_put(a["name"], f"jira:{ref}", out)
    return out


@app.get("/v1/admin/backup")
def admin_backup_estado(_: str = Depends(auth.require_admin)):
    return backup.estado()


@app.get("/v1/admin/bancos")
def admin_bancos(_: str = Depends(auth.require_admin)):
    return dba.estado()


@app.post("/v1/admin/bancos/{banco}/auditar")
def admin_banco_auditar(banco: str, _: str = Depends(auth.require_admin)):
    if banco not in dba.bancos():
        raise HTTPException(404, "banco não encontrado")
    return dba.auditar(banco)


@app.post("/v1/admin/bancos/{banco}/diagrama")
def admin_banco_diagrama(banco: str, _: str = Depends(auth.require_admin)):
    if banco not in dba.bancos():
        raise HTTPException(404, "banco não encontrado")
    return dba.diagrama(banco)


@app.get("/v1/admin/conversas")
def admin_conversas(_: str = Depends(auth.require_admin)):
    return conversas.estado()


@app.post("/v1/admin/backup")
def admin_backup_agora(_: str = Depends(auth.require_admin)):
    threading.Thread(target=backup.fazer, daemon=True, name="gateway-backup-agora").start()
    return {"ok": True, "iniciado": True}


@app.get("/v1/admin/ocioso")
def admin_ocioso(_: str = Depends(auth.require_admin)):
    """Dá para reiniciar o Gateway agora sem cortar trabalho? Fila de IA vazia, sem reserva de memória e sem pedido
    de Jira em andamento. Nasceu do KAN-220: o Gateway reiniciou no meio de um pedido de cards e só parte foi criada."""
    st = _q().status()
    motivos = []
    if st.get("active"):
        motivos.append("tarefa de IA rodando")
    if st.get("queue"):
        motivos.append(f"{len(st['queue'])} tarefa(s) de IA na fila")
    if st.get("reservas_memoria"):
        motivos.append("reserva de memória ativa")
    if jira.ocupado():
        motivos.append("pedido de cards no Jira em andamento")
    motivos += [f"trabalho em andamento: {n}" for n in janela.ocupado()]
    return {"ocioso": not motivos, "motivos": motivos}


@app.get("/v1/jira/fontes")
def jira_fontes(a: dict = Depends(auth.require_app)):
    """Quais épicos cada app ativa registra no Jira (só leitura, sem segredos). A janela de melhoria do Falador
    pergunta aqui qual é o épico do Investigador (fonte das melhorias) e o seu próprio (destino dos cards)."""
    apps = []
    for x in registry.all_apps():
        if x["status"] != "active":
            continue
        m = x["manifest"] or {}
        j = m.get("jira") or {}
        if m.get("jira_epic") or j:
            apps.append({"app": x["name"], "jira_epic": m.get("jira_epic"), "project": j.get("project"),
                         "parents": j.get("parents") or []})
    audit.record("jira", "fontes", app=a["name"])
    eu = next((x for x in apps if x["app"] == a["name"]), None)
    return {"site": jira.SITE, "eu": eu, "apps": apps}


@app.post("/v1/whatsapp/media/download")
def wa_media(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    code, data = whatsapp.media_download(a, body.get("message_id", ""))
    return JSONResponse(data, status_code=code)


@app.get("/v1/whatsapp/invite-info")
def wa_invite(invite: str, _: str = Depends(auth.require_admin)):
    r = whatsapp.sidecar("GET", "/internal/invite-info", params={"invite": invite}, timeout=30)
    return JSONResponse(r.json(), status_code=r.status_code)


@app.post("/v1/whatsapp/join-group")
def wa_join(body: dict = Body(...), _: str = Depends(auth.require_admin)):
    r = whatsapp.sidecar("POST", "/internal/join-group", json=body, timeout=30)
    audit.record("whatsapp", "joined_group", direction="admin", status="ok" if r.status_code == 200 else "error")
    return JSONResponse(r.json(), status_code=r.status_code)


@app.post("/v1/whatsapp/admin-group")
def wa_admin_group(body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    if body.get("jid"):
        whatsapp.set_admin_group(body["jid"])
        return {"ok": True, "jid": body["jid"]}
    code, data = whatsapp.create_admin_group(body.get("subject") or "Gateway · Admin")
    return JSONResponse(data, status_code=code)


@app.post("/v1/whatsapp/admin-notice")
def wa_admin_notice(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    """Apps podem mandar um aviso curto ao grupo admin (identificado com o nome da app)."""
    text = str(body.get("text", ""))[:1000]
    if not text:
        raise HTTPException(400, "texto vazio")
    return {"ok": whatsapp.notify_admin(f"[{a['name']}] {text}", key=f"app:{a['name']}:{text[:60]}", min_interval_s=60)}


@app.get("/v1/whatsapp/webhooks")
def wa_webhooks(_: str = Depends(auth.require_admin)):
    return {**whatsapp.queue_summary(), "unrouted": whatsapp.unrouted()}


@app.post("/v1/whatsapp/webhooks/retry")
def wa_retry(body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    return {"ok": True, "requeued": whatsapp.retry_dead(body.get("event_id"), body.get("app"))}


@app.post("/v1/whatsapp/default-target")
def wa_default(body: dict = Body(...), _: str = Depends(auth.require_admin)):
    whatsapp.set_default_target(body["app"], body["jid"], body.get("name", ""))
    return {"ok": True}


# ======================= interno (sidecar) =======================

@app.post("/internal/whatsapp/authorize", dependencies=[Depends(auth.require_internal)])
def int_authorize(body: dict = Body(...)):
    code, res = whatsapp.authorize(token=body.get("token") or "", action=body.get("action", ""), to=body.get("to"),
                                   file_path=body.get("file_path"), self_jid=body.get("self_jid"),
                                   self_lid=body.get("self_lid"), client_ref=body.get("client_ref"))
    return JSONResponse(res, status_code=code)


@app.post("/internal/whatsapp/sent", dependencies=[Depends(auth.require_internal)])
def int_sent(body: dict = Body(...)):
    whatsapp.sent(app=body.get("app", "?"), action=body.get("action", ""), to=body.get("to", ""),
                  message_id=body.get("message_id"), ok=bool(body.get("ok")), error=body.get("error"),
                  bytes_=body.get("bytes"), latency_ms=body.get("latency_ms"), client_ref=body.get("client_ref"))
    return {"ok": True}


@app.post("/internal/whatsapp/inbound", dependencies=[Depends(auth.require_internal)])
def int_inbound(body: dict = Body(...)):
    out = [whatsapp.inbound(m, upsert_type=body.get("type", ""), self_jid=body.get("self_jid"),
                            self_lid=body.get("self_lid")) for m in body.get("messages", [])]
    return {"ok": True, "results": out}


@app.post("/internal/whatsapp/event", dependencies=[Depends(auth.require_internal)])
def int_event(body: dict = Body(...)):
    ev = body.get("event", "")
    audit.record("whatsapp", ev, direction="admin", error=body.get("error"),
                 status={"session_connected": "ok", "qr_required": "pending"}.get(ev, "error"))
    # O Baileys cai e volta sozinho com frequência (ex.: "Stream Errored (ack)" a cada ~50 min, segundos fora).
    # Só vale aviso no grupo admin se ficou fora mais de 10 min — e um aviso só, na volta (fora do ar não dá
    # para mandar nada).
    if ev == "session_lost":
        if not db.kv_get("wa_lost_at"):
            db.kv_set("wa_lost_at", {"ts": time.time(), "error": body.get("error")})
    elif ev == "session_connected":
        lost = db.kv_get("wa_lost_at")
        db.kv_set("wa_lost_at", None)
        if lost and time.time() - lost["ts"] > 600:
            mins = round((time.time() - lost["ts"]) / 60)
            whatsapp.notify_admin(f"📵 WhatsApp ficou fora do ar por {mins} min "
                                  f"(desde {time.strftime('%H:%M', time.localtime(lost['ts']))}: "
                                  f"{lost.get('error') or 'sem detalhe'}). Já voltou.", key="wa_back", min_interval_s=60)
    return {"ok": True}


@app.get("/internal/whatsapp/default-target", dependencies=[Depends(auth.require_internal)])
def int_default_target(token: str = ""):
    a = whatsapp.resolve_app(token)
    if not a:
        return {"jid": None, "name": None}
    dt = whatsapp.default_target(a["name"]) or {}
    return {"app": a["name"], "jid": dt.get("jid") or a.get("manifest", {}).get("whatsapp", {}).get("group"),
            "name": dt.get("name")}


@app.post("/internal/whatsapp/filter-groups", dependencies=[Depends(auth.require_internal)])
def int_filter_groups(body: dict = Body(...)):
    a = whatsapp.resolve_app(body.get("token") or "")
    if not a or a.get("status") != "active":
        return JSONResponse({"ok": False, "error": "token ausente, inválido ou app bloqueada"}, status_code=401)
    groups = body.get("groups") or []
    if not a.get("admin"):
        wa = a["manifest"].get("whatsapp", {})
        allowed = set(wa.get("send_to", [])) | set(wa.get("receive_from", []))
        if "*" not in allowed:
            groups = [g for g in groups if g.get("id") in allowed]
    return {"ok": True, "groups": groups}


@app.post("/internal/whatsapp/set-target", dependencies=[Depends(auth.require_internal)])
def int_set_target(body: dict = Body(...)):
    a = whatsapp.resolve_app(body.get("token") or "")
    if not a:
        return JSONResponse({"ok": False, "error": "token inválido"}, status_code=401)
    jid = whatsapp.normalize_jid(body.get("jid") or "")
    if jid:
        code, res = whatsapp.authorize(token=body.get("token") or "", action="set_target", to=jid, file_path=None,
                                       self_jid=body.get("self_jid"), self_lid=body.get("self_lid"))
        if code != 200:
            return JSONResponse(res, status_code=code)
    whatsapp.set_default_target(a["name"], jid, body.get("name", ""))
    return {"ok": True, "app": a["name"], "jid": jid}


# ======================= processos =======================

@app.get("/v1/procs")
def procs_snapshot(_: str = Depends(auth.require_admin)):
    return procs.snapshot()


@app.post("/v1/procs/jobs/{label}/{action}")
def procs_job(label: str, action: str, force: bool = False, _: str = Depends(auth.require_admin)):
    fn = {"stop": lambda: procs.job_stop(label, force=force), "start": lambda: procs.job_start(label),
          "restart": lambda: procs.job_restart(label)}.get(action)
    if not fn:
        raise HTTPException(400, "ação: stop | start | restart")
    return fn()


@app.post("/v1/procs/kill/{pid}")
def procs_kill(pid: int, force: bool = False, _: str = Depends(auth.require_admin)):
    r = procs.kill_tree(pid, force=force)
    audit.record("procs", "killed", target=str(pid), direction="admin", status="ok" if r.get("ok") else "error",
                 error=r.get("error"))
    return r


@app.post("/v1/procs/stop-all")
def procs_stop_all(_: str = Depends(auth.require_admin)):
    r = procs.stop_all()
    return r


@app.post("/v1/procs/desligar-tudo")
def procs_desligar_tudo(_: str = Depends(auth.require_admin)):
    threading.Timer(2, procs.desligar_tudo).start()      # responde antes: a função mata o próprio gateway
    return {"ok": True}


# ======================= auditoria =======================

@app.get("/v1/audit")
def get_audit(app_name: Optional[str] = None, module: Optional[str] = None, target: Optional[str] = None,
              since: Optional[float] = None, since_h: Optional[int] = None, status: Optional[str] = None,
              q: Optional[str] = None, ocultar_ruido: bool = False, limit: int = 200,
              a: dict = Depends(auth.require_app)):
    if not a.get("admin"):
        app_name = a["name"]
    if since is None and since_h and int(since_h) > 0:
        since = time.time() - int(since_h) * 3600
    eventos = audit.list_events(
        app_name, module, target, since, limit,
        status=status, q=q, ocultar_ruido=ocultar_ruido,
    )
    return {
        "events": eventos,
        "resumo_24h": audit.resumo_janela(horas=24) if a.get("admin") else None,
    }


@app.post("/v1/audit/log")
def post_audit_log(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    """Permite que qualquer app registrada envie eventos/erros internos para o log central (Nêmesis/Auditoria)."""
    action = str(body.get("action") or "evento").strip()[:100]
    module = str(body.get("module") or (a["name"] if not a.get("admin") else "app")).strip()[:40]
    app_nm = None if a.get("admin") and not body.get("app") else (str(body.get("app")) if a.get("admin") else a["name"])
    st = str(body.get("status") or "ok").strip().lower()[:20]
    if st not in ("ok", "erro", "error", "failed", "warn", "denied", "info"):
        st = "ok"
    audit.record(
        module, action,
        app=app_nm,
        direction=str(body.get("direction") or "app")[:20],
        target=str(body.get("target") or "")[:120] or None,
        kind=str(body.get("kind") or "")[:40] or None,
        status=st,
        error=str(body.get("error") or "")[:300] or None,
        latency_ms=int(body["latency_ms"]) if body.get("latency_ms") is not None else None,
    )
    return {"ok": True}


@app.get("/v1/quiron/memoria")
def quiron_memoria_estado(a: dict = Depends(auth.require_app)):
    from . import quiron_memoria
    return {"metricas": quiron_memoria.metricas(time.time()), "historico": db.kv_get("quiron_memoria_hist") or []}


@app.get("/v1/horai")
def horai_estado(_: str = Depends(auth.require_admin)):
    from . import horai
    return horai.dossie(time.time())


@app.get("/v1/talos")
def talos_estado(_: str = Depends(auth.require_admin)):
    from . import talos
    return {**talos.dossie(time.time()), "historico": db.kv_get("talos_analises") or []}


@app.post("/v1/talos/analise")
def talos_analise(corpo: dict, _: str = Depends(auth.require_admin)):
    from . import talos
    agora = time.time()
    r = talos.aplicar_analise(_q(), corpo, agora)
    if r["risco"] == "alto":
        whatsapp.notify_admin(f"🗿 Talos: risco alto no Mac. {r['diagnostico'][:300]} {r['recomendacao'][:300]}",
                              key="talos_risco", min_interval_s=6 * 3600)
    return r


@app.get("/memoria")
def talos_atalho():
    return RedirectResponse("/#talos")


# ======================= vigia =======================

def _registrar_critico_sem_alivio(q, mem: dict, n_ejetados: int, talos_agiu: bool, agora: float) -> bool:
    """Registra `memory_critical` apenas quando nenhum alívio ocorreu nem está em andamento."""
    if n_ejetados != 0 or talos_agiu or mem["livre_gb"] >= 1.5 or mem["swap_gb"] < 4.0:
        return False
    ativo_meta = getattr(getattr(q, "_active", None), "meta", None)
    if isinstance(ativo_meta, dict) and ativo_meta.get("freio_pedido"):
        return False
    from . import quiron_memoria, talos
    if q.ocupada_local() and talos.aperto_novo(agora):
        audit.record("core", "memory_critical", status="error",
                     error="memory_critical: RAM baixa e swap pesado com fila ocupada (nada ejetado)")
    quiron_memoria.agir(q, agora)
    return True


def _mem_loop():
    """Guardião de memória (10 s): o Mac não pode travar — o WindowServer trava comprimindo RAM."""
    aviso_desde, critico = 0.0, False
    while True:
        try:
            mem = macmem.estado(max_age_s=0)
            talos_agiu = False
            try:
                from . import talos
                talos_agiu = bool(talos.olhar(_q(), time.time(), mem))
            except Exception:  # noqa: BLE001
                log.exception("vigia do Talos falhou")
            from . import talos
            talos.cuidar(_q(), time.time(), mem, whatsapp.notify_admin)
            if mem["nivel"] < macmem.CRITICO:
                critico = False
            if mem["nivel"] >= macmem.CRITICO:
                n = _q().aliviar_memoria()
                # 21/12/2026 (Tártaro, família ram_oom de core/hestia): pressão crítica do macOS é aviso do Mac,
                # não falha do Gateway. Só vira erro no Tártaro se a autocura não resolveu: fila ocupada (nada
                # ejetado nem freado) com RAM baixa e swap pesado. Sem números no bruto: cada rajada não vira linha nova.
                _registrar_critico_sem_alivio(_q(), mem, n, talos_agiu, time.time())
                critico = True
                whatsapp.notify_admin(f"🧠 Memória do Mac em nível crítico (livre {mem['livre_gb']} GB, swap "
                                      f"{mem['swap_gb']} GB). Tirei {n} modelo(s) da RAM.",
                                      key="mem_critical", min_interval_s=1800)
            elif mem["nivel"] >= macmem.AVISO:
                aviso_desde = aviso_desde or time.time()
                if time.time() - aviso_desde > 120 and _q().aliviar_memoria():
                    audit.record("core", "memory_relief", error=f"livre {mem['livre_gb']} GB")
            else:
                aviso_desde = 0.0
        except Exception:  # noqa: BLE001
            log.exception("erro no guardião de memória")
        time.sleep(10)


def _disk_loop():
    """Faxineiro do SSD (5 min): mantém GATEWAY_DISK_ALVO_GB livres. Apaga modelo parado só abaixo da reserva."""
    time.sleep(60)
    while True:
        try:
            for nome in disco.rotacionar_logs(config.ROOT / "logs"):
                audit.record("core", "log_rotated", target=nome)
        except Exception:  # noqa: BLE001
            log.exception("erro ao rotacionar logs")
        try:   # modelo parado não fica no disco enquanto não houver 150 GB livres
            for nome in disco.apagar_modelos_ociosos(_q()):
                log.info("agente do disco: %s saiu do disco (parado)", nome)
        except Exception:  # noqa: BLE001
            log.exception("erro ao tirar modelos parados")
        try:
            livre = disco.livre_gb()
            if livre < disco.ALVO_GB:
                # espaço SEMPRE (Felipe, 02/12): abaixo do alvo já pode apagar modelo (baixa de novo sob demanda)
                r = disco.garantir(disco.ALVO_GB, _q(), pode_apagar_modelo=True, motivo="vigia")
                if r["livre_gb"] < disco.RESERVA_GB:
                    whatsapp.notify_admin(f"💾 SSD com {r['livre_gb']} GB livres mesmo depois da faxina "
                                          f"(reserva {disco.RESERVA_GB:.0f} GB). Preciso que você escolha o que apagar.",
                                          key="disk_short", min_interval_s=6 * 3600)
        except Exception:  # noqa: BLE001
            log.exception("erro no faxineiro do SSD")
        time.sleep(300)


def _app_parou(nome: str) -> None:
    """Parada mandada (painel, CLI, Talos abrindo memória) não é queda: só a que ninguém pediu vira erro e aviso."""
    if db.kv_get(f"intent_stop:{nome}"):
        audit.record("procs", "app_stopped", app=nome, direction="admin")
    else:
        whatsapp.notify_admin(f"💥 App *{nome}* caiu sozinha.", key=f"down:{nome}")
        audit.record("procs", "app_down", app=nome, status="error")


def _vigiar_app(nome: str, rodando: Optional[bool], ultimo: dict, suspeitas: set) -> None:
    """Só é queda se duas leituras seguidas acharem a app parada: reinício e falha do launchctl não contam."""
    prev = ultimo.get(nome)
    if prev is True and rodando is False:
        if nome not in suspeitas:
            suspeitas.add(nome)
            return
        _app_parou(nome)
    suspeitas.discard(nome)
    if prev is False and rodando is True:
        audit.record("procs", "app_up", app=nome)
        db.kv_set(f"intent_stop:{nome}", None)   # voltou: a próxima queda volta a ser aviso
    ultimo[nome] = rodando


def _watch_loop():
    last_running: dict[str, Optional[bool]] = {}
    suspeitas: set[str] = set()
    last_wa: Optional[bool] = None
    last_purge = 0.0
    while True:
        try:
            for a in registry.all_apps():
                if a["status"] != "active":
                    continue
                _vigiar_app(a["name"], procs.app_health(a)["running"], last_running, suspeitas)
                if not a["catalog_synced"] and time.time() - a["updated_at"] > 60:
                    catalog.sync_app(a)
            st = whatsapp.sidecar_status()
            conn = bool(st.get("connected"))
            if last_wa is True and not conn:
                audit.record("whatsapp", "session_lost", status="error", error=st.get("last_error"))
            last_wa = conn
            if _q().status()["stuck"]:
                whatsapp.notify_admin("🐢 Fila de IA sem progresso há mais de 10 min.", key="ai_stuck", min_interval_s=1800)
            if time.time() - last_purge > 6 * 3600:
                audit.purge_old()
                last_purge = time.time()
        except Exception:  # noqa: BLE001
            log.exception("erro no vigia")
        time.sleep(30)


@app.on_event("startup")
def _startup():
    import anyio.to_thread
    anyio.to_thread.current_default_thread_limiter().total_tokens = 200
    db.conn()
    from . import talos
    talos.cadastrar()
    _q()
    import os
    from . import ambiente
    if not ambiente.efeitos_externos(os.environ):   # QA e dev: sem agentes, sem WhatsApp
        audit.record("core", "gateway_started", direction="admin")
        return
    whatsapp.start_delivery_worker()
    whatsapp.start_outbox_worker()
    backup.start_worker()           # backup diário dos bancos no Drive, 03:30 (gateway/backup.py)
    conversas.start_worker()        # conversas do Claude Code no banco, a cada 5 min (gateway/conversas.py)
    # nenhum modelo fica na memória sem uso (Felipe, 03/12/2026): ao ligar, tira o que ficou carregado de antes
    threading.Thread(target=lambda: _q().evict_all(), daemon=True, name="gateway-ejetar-ao-ligar").start()
    threading.Thread(target=reinicio.retomar_pendentes, daemon=True,   # app que o reinício pausou e o Gateway
                     name="gateway-retomar").start()                   # caiu antes de retomar
    disco.start_worker()            # agente do disco: varre quem ocupa o SSD de hora em hora (fora do Drive)
    dba.start_worker()              # agente de banco: auditoria diária de todos os bancos (gateway/dba.py)
    from . import argos, arquimedes, atlas, caronte, cerbero, demeter, egide, hermes, jano_guardiao, hestia, iris, mnemosine, nemesis, odisseu, playbooks, prometeu, resultado, semideuses, socrates, zeus_haiku
    playbooks.garantir_playbooks()  # garante os 15 Manuais Operacionais (.md) dos agentes em docs/playbooks/
    try:
        playbooks.sincronizar_enxoval_playbooks()
    except Exception:
        log.warning("falha ao sincronizar enxoval nos playbooks", exc_info=True)
    if os.environ.get("GATEWAY_SDLC", "1") != "0":   # a esteira só começa card que cabe antes da janela de subida
        from . import sdlc_agente
        if not getattr(sdlc_agente, "_na_janela", False):    # o startup roda mais de uma vez
            sdlc_agente._rodada = janela.guardar("esteira", sdlc_agente._rodada,
                                                 {"status": "pulado", "motivo": "janela de subida"})
            sdlc_agente._na_janela = True
    atlas.start_worker()            # agente Atlas: sustenta e melhora a esteira SDLC usando fila de IA (P0)
    cerbero.start_worker()          # agente Cérbero: guardião autônomo da Fila de IA, RAM e processos zumbis
    odisseu.start_worker()          # agente Odisseu: audita e refina cards no Jira antes da esteira SDLC
    hestia.start_worker()           # agente Héstia: guardiã do SSD, PostgreSQL e backups (N2: Hefesto)
    egide.start_worker()            # agente Égide: escudo DevSecOps contínuo e SBOM (N2: Zeus)
    hermes.start_worker()           # agente Hermes: mensageiro de WhatsApp, webhooks e apps (N2: Apolo)
    prometeu.start_worker()         # agente Prometeu: benchmarks e escada de modelos locais (N2: Métis)
    argos.start_worker()            # agente Argos: guardião de cem olhos das apps registradas (N2: Ártemis)
    mnemosine.start_worker()        # agente Mnemosine: guardiã do catálogo OpenMetadata e FKs (N2: Clio)
    nemesis.start_worker()          # agente Nêmesis: guardiã da auditoria e conformidade (N2: Dike)
    arquimedes.start_worker()       # agente Arquimedes: valida % dos 8 pilares da arquitetura e N2 offline (N2: Euclides)
    demeter.start_worker()          # agente Deméter: guardiã dos bancos PostgreSQL, FKs, diagramas e backups (N2: Perséfone)
    jano_guardiao.start_worker()     # agente Jano: vigia a porta da prod (N2: Hécate)
    caronte.start_worker()           # agente Caronte: cobra as moedas dos erros (N2: Érebo)
    socrates.start_worker()         # agente Sócrates: moscardo incansável que questiona TODOS os KPIs (Olimpo→N1→N2, N2: Platão)
    iris.start_worker()             # agente Íris: mensageira externa (Muse) & fila prioritária `iris/prioridade-total`
    semideuses.start_worker()       # Semideuses: vigiam erros das apps, aplicam autocura segura e delegam ao N2
    ariadne.iniciar()               # Ariadne: entrega que não entrou vira orientação (agy)
    from . import horai
    horai.start_worker()            # agente Hórai: dona da janela, por enquanto só observa e avisa
    zeus_haiku.start()              # Zeus: tarefa de app parada há mais de 10 min vira pedido de prioridade
    from . import zeus_aceite
    zeus_aceite.start()             # Zeus aceita o que a esteira aprovou; com dúvida, chama o Felipe
    resultado.start_worker()        # métricas de resultado: coleta, mede e aplica a consequência a cada 15 min
    threading.Thread(target=_watch_loop, daemon=True, name="gateway-watch").start()
    threading.Thread(target=_mem_loop, daemon=True, name="gateway-mem").start()
    threading.Thread(target=_disk_loop, daemon=True, name="gateway-disk").start()
    try:
        garimpo.retomar_se_ligado()   # o garimpo continua de onde parou depois de reiniciar
    except Exception:  # noqa: BLE001
        log.warning("garimpo não retomou", exc_info=True)
    def _omega_boot():
        try:
            from . import omega
            omega.calcular_omega(forcar=False, persistir=True)
        except Exception:
            log.warning("omega boot sync falhou", exc_info=True)
    threading.Thread(target=_omega_boot, daemon=True, name="gateway-omega-boot").start()
    audit.record("core", "gateway_started", direction="admin")


def run():
    import uvicorn
    if not config.ADMIN_TOKEN or not config.INTERNAL_TOKEN:
        raise SystemExit("Defina ADMIN_TOKEN e INTERNAL_TOKEN no .env (scripts/gw init cria os dois).")
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="info")


if __name__ == "__main__":
    run()
