"""Rotas FastAPI dos Semideuses — chat interativo por projeto e pedido de Milagres (cards SDD no Jira)."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException

from . import auth, semideuses

router = APIRouter()


@router.get("/v1/semideuses")
def semideuses_publico():
    return semideuses.estado_completo()


@router.get("/v1/admin/semideuses")
def semideuses_admin(_: str = Depends(auth.require_admin)):
    return semideuses.estado_completo()


@router.get("/v1/admin/semideuses/{app}")
def semideus_detalhe(app: str, _: str = Depends(auth.require_admin)):
    try:
        return semideuses.detalhe_semideus(app)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


@router.post("/v1/admin/semideuses/{app}/chat")
def semideus_chat(
    app: str,
    body: dict = Body(...),
    _: str = Depends(auth.require_admin),
):
    mensagem = str((body or {}).get("mensagem") or "")
    try:
        return semideuses.conversar(app, mensagem)
    except ValueError as e:
        code = 404 if "não encontrada" in str(e) else 400
        raise HTTPException(code, str(e)) from e


@router.post("/v1/admin/semideuses/{app}/milagre")
def semideus_milagre(
    app: str,
    body: dict = Body(...),
    _: str = Depends(auth.require_admin),
):
    titulo = str((body or {}).get("titulo") or "")
    descricao = str((body or {}).get("descricao") or "")
    try:
        return semideuses.pedir_milagre(app, titulo, descricao)
    except ValueError as e:
        code = 404 if "não encontrada" in str(e) else 400
        raise HTTPException(code, str(e)) from e
    except Exception as e:
        raise HTTPException(502, f"falha ao criar card no Jira: {e}") from e


@router.post("/v1/admin/semideuses/{app}/limpar-chat")
def semideus_limpar_chat(app: str, _: str = Depends(auth.require_admin)):
    try:
        return semideuses.limpar_chat(app)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
