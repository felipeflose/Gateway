"""Rotas FastAPI do agente Cérbero (guardião autônomo da Fila de IA, RAM e processos zumbis)."""
from __future__ import annotations

import threading

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from . import atlas, auth, cerbero

router = APIRouter()


@router.get("/v1/cerbero")
def cerbero_publico():
    return cerbero.estado_completo()


@router.get("/v1/admin/cerbero")
def cerbero_admin(_: str = Depends(auth.require_admin)):
    return cerbero.estado_completo()


@router.post("/v1/admin/cerbero/rodar")
def cerbero_rodar(
    forcar_ram: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    return cerbero.rodar_ciclo(forcar_ram=forcar_ram)


@router.post("/v1/admin/cerbero/limpar-zumbis")
def cerbero_limpar_zumbis(_: str = Depends(auth.require_admin)):
    a1 = cerbero.limpar_zumbis_fila()
    a2 = cerbero.cacar_processos_zumbis()
    a3 = cerbero.destravar_fila()
    return {"ok": True, "acoes": a1 + a2 + a3}


@router.post("/v1/admin/cerbero/liberar-ram")
def cerbero_liberar_ram(_: str = Depends(auth.require_admin)):
    a1 = cerbero.liberar_reservas_expiradas()
    a2 = cerbero.gerir_memoria_ram(forcar=True)
    a3 = cerbero.destravar_fila()
    return {"ok": True, "acoes": a1 + a2 + a3}


@router.post("/v1/admin/cerbero/diagnosticar")
def cerbero_diagnosticar(
    sync: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    if sync:
        return cerbero.diagnosticar_com_ia()
    threading.Thread(target=cerbero.diagnosticar_com_ia, name="cerbero-diagnostico-ia", daemon=True).start()
    return {"ok": True, "status": "iniciado"}


@router.post("/v1/admin/cerbero/pausar")
def cerbero_pausar(_: str = Depends(auth.require_admin)):
    return cerbero.set_pausado(True)


@router.post("/v1/admin/cerbero/retomar")
def cerbero_retomar(_: str = Depends(auth.require_admin)):
    return cerbero.set_pausado(False)


@router.post("/v1/admin/cerbero/delegar")
def cerbero_delegar(
    body: dict = Body(...),  # noqa: B008
    _: str = Depends(auth.require_admin),
):
    if not body.get("titulo") or not body.get("acao_pedida"):
        raise HTTPException(400, "titulo e acao_pedida são obrigatórios")
    return atlas.criar_delegacao(
        alvo=str(body.get("alvo") or "cerbero:infra"),
        titulo=str(body["titulo"]),
        acao_pedida=str(body["acao_pedida"]),
        contexto=str(body.get("contexto") or ""),
        prioridade=str(body.get("prioridade") or "alta"),
        app=body.get("app"),
        arquivos_sugeridos=str(body.get("arquivos_sugeridos") or "gateway/ai_queue.py"),
        origem="cerbero",
    )
