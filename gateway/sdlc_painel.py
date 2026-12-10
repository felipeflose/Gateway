from fastapi import APIRouter, Depends, HTTPException
from . import auth, db

router = APIRouter()

@router.get("/v1/sdlc")
def sdlc_publico():
    return _estado()


@router.get("/v1/admin/sdlc")
def sdlc_status(_: str = Depends(auth.require_admin)):
    return _estado()


def _estado():
    tarefas = db.query("SELECT task_id AS id, model, status, created_at, started_at, finished_at FROM ai_tasks WHERE category = ? ORDER BY created_at DESC LIMIT 40", ("sdlc",))
    tarefas = [{"id": t["id"], "model": t["model"], "status": t["status"], "created_at": t["created_at"], "started_at": t["started_at"], "finished_at": t["finished_at"], "segundos": round((t["finished_at"] or t["started_at"] or t["created_at"]) - (t["started_at"] or t["created_at"]))} for t in tarefas]
    execucoes = db.kv_get("sdlc_execucoes") or []
    return {"tarefas": tarefas, "execucoes": execucoes, "ultima_rodada": db.kv_get("sdlc_ultima_rodada")}


@router.post("/v1/admin/sdlc/{key}/aplicar")
def sdlc_aplicar(key: str, _: str = Depends(auth.require_admin)):
    from . import sdlc_agente
    from .sdlc import SdlcErro
    try:
        return sdlc_agente.aplicar(key, sdlc_agente._jira())
    except SdlcErro as e:
        raise HTTPException(409, str(e))


@router.on_event("startup")
def _ligar_agente():
    from . import sdlc_agente
    sdlc_agente.start_worker()
