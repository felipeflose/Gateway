"""Gateway — núcleo HTTP. Rodar: .venv/bin/python -m gateway.main"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse

from . import ai_queue, audit, auth, catalog, config, db, model_cards, procs, registry, whatsapp

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("gateway")

app = FastAPI(title="Gateway", version="1.0", docs_url="/docs", redoc_url=None)
PANEL = Path(__file__).with_name("panel.html")
STARTED = time.time()


def _q() -> ai_queue.AIQueue:
    return ai_queue.get_queue()


@app.exception_handler(ai_queue.QueueDenied)
async def _denied(_: Request, exc: ai_queue.QueueDenied):
    return JSONResponse({"ok": False, "error": str(exc)}, status_code=403)


@app.exception_handler(registry.ManifestError)
async def _bad_manifest(_: Request, exc: registry.ManifestError):
    return JSONResponse({"ok": False, "error": f"manifesto inválido: {exc}"}, status_code=422)


# ======================= geral =======================

@app.get("/health")
def health():
    return {"ok": True, "uptime_s": int(time.time() - STARTED)}


@app.get("/", response_class=HTMLResponse)
def panel():
    return HTMLResponse(PANEL.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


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
                     "default_target": whatsapp.default_target(a["name"])})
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
            "alerts": alerts, "uptime_s": int(time.time() - STARTED)}


# ======================= registro de apps =======================

@app.post("/v1/apps/register")
def register_app(manifest: dict = Body(...), rotate_token: bool = False, _: str = Depends(auth.require_admin)):
    a, token = registry.register(manifest, rotate_token=rotate_token)
    ok, err = catalog.sync_app(a)
    whatsapp.notify_admin(f"📦 App *{a['name']}* registrada/atualizada — {a['manifest'].get('description', '')}"
                          + ("" if ok else f"\n⚠️ catálogo: {err}"), key=f"reg:{a['name']}", min_interval_s=5)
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


@app.post("/v1/apps/{name}/{action}")
def app_action(name: str, action: str, _: str = Depends(auth.require_admin)):
    if not registry.get(name):
        raise HTTPException(404, "app não registrada")
    if action == "block":
        registry.set_status(name, "blocked")
        n = _q().cancel_app(name)
        whatsapp.notify_admin(f"⛔ App *{name}* bloqueada (sem IA nem WhatsApp). {n} tarefa(s) de IA canceladas.",
                              key=f"block:{name}", min_interval_s=5)
        return {"ok": True, "cancelled_ai_tasks": n}
    if action == "unblock":
        registry.set_status(name, "active")
        whatsapp.notify_admin(f"✅ App *{name}* desbloqueada.", key=f"unblock:{name}", min_interval_s=5)
        return {"ok": True}
    if action == "stop":
        r = procs.app_stop(name)
        whatsapp.notify_admin(f"🛑 App *{name}* desligada pelo painel.", key=f"stop:{name}", min_interval_s=5)
        return r
    if action == "start":
        r = procs.app_start(name)
        whatsapp.notify_admin(f"▶️ App *{name}* ligada pelo painel.", key=f"start:{name}", min_interval_s=5)
        return r
    if action == "restart":
        procs.app_stop(name)
        return procs.app_start(name)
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
    whatsapp.notify_admin(f"🗑️ App *{name}* removida do Gateway.", key=f"del:{name}", min_interval_s=5)
    return {"ok": True, "catalog_removed": r.status_code in (200, 404)}


# ======================= fila de IA =======================

def _ai_submit(a: dict, kind: str, body: dict) -> Any:
    ref = body.get("client_ref")
    prev = audit.idem_get(a["name"], f"ai:{ref}") if ref else None
    if prev is not None:
        return {**prev, "duplicate": True}
    if kind == "embed":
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
    t = _q().submit(a, kind=kind, model=body.get("model", ""), payload=payload, category=body.get("category"),
                    title=body.get("title", ""), priority=body.get("priority"),
                    auto_lifecycle=bool(body.get("auto_lifecycle")), caller=body.get("caller"))
    if body.get("wait") is False:
        return {"ok": True, "task_id": t.task_id, "status": t.status, "priority": t.priority}
    try:
        result = _q().wait(t, float(body.get("timeout", 600)))
    except ai_queue.FutTimeout:
        return JSONResponse({"ok": False, "task_id": t.task_id, "status": t.status,
                             "error": "tempo esgotado; a tarefa continua na fila (consulte /v1/ai/tasks/{id})"},
                            status_code=504)
    except Exception as e:  # noqa: BLE001
        return JSONResponse({"ok": False, "task_id": t.task_id, "status": t.status, "error": str(e)},
                            status_code=502)
    out = _result_payload(t, result)
    if ref:
        audit.idem_put(a["name"], f"ai:{ref}", out)
    return out


def _result_payload(t: ai_queue.Task, result: Any) -> dict:
    out = {"ok": True, "task_id": t.task_id, "model": t.model, "priority": t.priority,
           "duration_s": t.public()["duration_s"], "num_ctx": t.meta.get("num_ctx")}
    if t.kind == "embed":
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


@app.post("/v1/ai/embed")
def ai_embed(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _ai_submit(a, "embed", body)


@app.get("/v1/ai/tasks/{task_id}")
def ai_task(task_id: str, a: dict = Depends(auth.require_app)):
    t = _q().get(task_id)
    if t and (a.get("admin") or t.app == a["name"]):
        res = t.public()
        if t.status == "completed":
            res.update(_result_payload(t, t.result))
        return res
    row = db.one("SELECT * FROM ai_tasks WHERE task_id=?", (task_id,))
    if not row or (not a.get("admin") and row["app"] != a["name"]):
        raise HTTPException(404, "tarefa não encontrada")
    return {**row, "note": "resultado expirado (fica 1 h em memória)"}


@app.delete("/v1/ai/tasks/{task_id}")
def ai_cancel(task_id: str, a: dict = Depends(auth.require_app)):
    return {"ok": _q().cancel(task_id, by_app=a["name"])}


@app.get("/v1/ai/status")
def ai_status(a: dict = Depends(auth.require_app)):
    st = _q().status()
    if not a.get("admin"):
        st["queue"] = [t for t in st["queue"] if t["app"] == a["name"]]
    return st


@app.get("/v1/ai/models")
def ai_models(_: dict = Depends(auth.require_app)):
    q = _q()
    return {"installed": q.installed_models(), "loaded": q.loaded_models(), "pins": q.pins()}


# ---------- ficha técnica dos modelos (docs/PROPOSTA_FICHA_TECNICA_MODELOS.md) ----------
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


@app.post("/v1/ai/admin/{action}")
def ai_admin(action: str, body: dict = Body(default={}), who: dict = Depends(require_queue_control)):
    q = _q()
    if not who.get("admin"):
        audit.record("ai", f"control_{action}", app=who["name"], direction="admin")
        if action in ("exclusive-ollama", "evict-after-task", "category-priorities"):
            raise HTTPException(403, "só o admin muda a configuração da fila")
    if action == "pause":
        q.pause(close_ollama=bool(body.get("close_ollama")))
        whatsapp.notify_admin("⏸️ Fila de IA pausada" + (" (Ollama será fechado)" if body.get("close_ollama") else ""),
                              key="ai_pause", min_interval_s=5)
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
        ok, why = q.delete_model(body["model"])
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
    st = whatsapp.sidecar_status()
    if not st.get("connected"):
        return JSONResponse({"ok": False, "error": f"WhatsApp não conectado ({st.get('status')})"}, status_code=503)
    code, res = whatsapp.authorize_app(a, action=kind, to=body.get("to"),
                                       file_path=body.get("video_path") or body.get("file_path"),
                                       self_jid=st.get("self_jid"), self_lid=st.get("self_lid"),
                                       client_ref=body.get("client_ref"))
    if code != 200 or res.get("duplicate"):
        return JSONResponse(res, status_code=code)
    t0 = time.time()
    r = whatsapp.sidecar("POST", "/internal/send", json={**body, "app": a["name"], "to": res["to"], "kind": kind},
                         timeout=900)
    data = r.json()
    whatsapp.sent(app=a["name"], action=kind, to=res["to"], message_id=data.get("message_id"),
                  ok=r.status_code == 200 and bool(data.get("ok")), error=data.get("error"),
                  bytes_=data.get("bytes"), latency_ms=int((time.time() - t0) * 1000), client_ref=body.get("client_ref"))
    return JSONResponse(data, status_code=r.status_code)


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
        whatsapp.notify_admin("Este grupo agora recebe os comunicados do Gateway.", key="admin_set", min_interval_s=1)
        return {"ok": True, "jid": body["jid"]}
    code, data = whatsapp.create_admin_group(body.get("subject") or "Gateway · Admin")
    if code == 200:
        whatsapp.notify_admin("Grupo admin criado. Aqui chegam: apps registradas/bloqueadas/desligadas, queda do "
                              "WhatsApp, webhooks mortos, fila de IA travada e apps que caíram.",
                              key="admin_created", min_interval_s=1)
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
    if ev == "session_lost":
        whatsapp.notify_admin(f"📵 WhatsApp caiu: {body.get('error') or 'sem detalhe'}", key="wa_lost")
    if ev == "session_connected":
        whatsapp.notify_admin("📶 WhatsApp conectado.", key="wa_conn")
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
    r = fn()
    if action == "stop" and r.get("ok"):
        whatsapp.notify_admin(f"🛑 Job *{label}* desligado pelo painel.", key=f"job:{label}", min_interval_s=5)
    return r


@app.post("/v1/procs/kill/{pid}")
def procs_kill(pid: int, force: bool = False, _: str = Depends(auth.require_admin)):
    r = procs.kill_tree(pid, force=force)
    audit.record("procs", "killed", target=str(pid), direction="admin", status="ok" if r.get("ok") else "error",
                 error=r.get("error"))
    return r


@app.post("/v1/procs/stop-all")
def procs_stop_all(_: str = Depends(auth.require_admin)):
    r = procs.stop_all()
    whatsapp.notify_admin("🛑 *Parar tudo* acionado no painel: todas as apps registradas foram desligadas.",
                          key="stop_all", min_interval_s=5)
    return r


# ======================= auditoria =======================

@app.get("/v1/audit")
def get_audit(app_name: Optional[str] = None, module: Optional[str] = None, target: Optional[str] = None,
              since: Optional[float] = None, limit: int = 100, a: dict = Depends(auth.require_app)):
    if not a.get("admin"):
        app_name = a["name"]
    return {"events": audit.list_events(app_name, module, target, since, limit)}


# ======================= vigia =======================

def _watch_loop():
    last_running: dict[str, Optional[bool]] = {}
    last_wa: Optional[bool] = None
    last_purge = 0.0
    while True:
        try:
            for a in registry.all_apps():
                if a["status"] != "active":
                    continue
                r = procs.app_health(a)["running"]
                prev = last_running.get(a["name"])
                if prev is True and r is False:
                    whatsapp.notify_admin(f"💥 App *{a['name']}* parou de rodar.", key=f"down:{a['name']}")
                    audit.record("procs", "app_down", app=a["name"], status="error")
                if prev is False and r is True:
                    audit.record("procs", "app_up", app=a["name"])
                last_running[a["name"]] = r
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
    _q()
    whatsapp.start_delivery_worker()
    threading.Thread(target=_watch_loop, daemon=True, name="gateway-watch").start()
    audit.record("core", "gateway_started", direction="admin")


def run():
    import uvicorn
    if not config.ADMIN_TOKEN or not config.INTERNAL_TOKEN:
        raise SystemExit("Defina ADMIN_TOKEN e INTERNAL_TOKEN no .env (scripts/gw init cria os dois).")
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="info")


if __name__ == "__main__":
    run()
