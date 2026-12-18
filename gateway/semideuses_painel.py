"""Rotas FastAPI dos Semideuses — painel admin, API por app (`/v1/meu-semideus`) e endpoint local `/semideus`."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, Response

from . import auth, maturidade_semideuses, semideuses

router = APIRouter()


def _chamar_chat(app: str, body: dict) -> dict:
    mensagem = str((body or {}).get("mensagem") or "")
    try:
        return semideuses.conversar(app, mensagem)
    except ValueError as e:
        code = 404 if "não encontrada" in str(e) else 400
        raise HTTPException(code, str(e)) from e


def _chamar_milagre(app: str, body: dict) -> dict:
    titulo = str((body or {}).get("titulo") or "")
    descricao = str((body or {}).get("descricao") or "")
    try:
        return semideuses.pedir_milagre(app, titulo, descricao)
    except ValueError as e:
        code = 404 if "não encontrada" in str(e) else 400
        raise HTTPException(code, str(e)) from e
    except Exception as e:
        raise HTTPException(502, f"falha ao criar card no Jira: {e}") from e


def _chamar_detalhe(app: str) -> dict:
    try:
        return semideuses.detalhe_semideus(app)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


def _chamar_limpar(app: str) -> dict:
    try:
        return semideuses.limpar_chat(app)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


def _chamar_diagnosticar(app: str) -> dict:
    try:
        return semideuses.diagnosticar_e_tratar(app, usar_llm=True, publicar_no_chat=True)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


def _chamar_maturidade(app: str, forcar: bool = False) -> dict:
    try:
        return maturidade_semideuses.obter_maturidade_completa(app, forcar=forcar)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


def _chamar_delegar_esteira(app: str, body: dict) -> dict:
    b = body or {}
    try:
        return semideuses.delegar_ajustes_esteira(
            app,
            codigos=b.get("codigos"),
            limite=int(b.get("limite") or 10),
            simular=bool(b.get("simular")),
            ajuste_livre=b.get("ajuste_livre"),
        )
    except ValueError as e:
        code = 404 if "não encontrada" in str(e) else 400
        raise HTTPException(code, str(e)) from e
    except Exception as e:
        raise HTTPException(502, f"falha ao delegar ajustes para a esteira: {e}") from e


# ======================= Painel Gateway (Admin / Público) =======================

@router.get("/v1/semideuses")
def semideuses_publico():
    return semideuses.estado_completo()


@router.get("/v1/semideuses/maturidade")
def semideuses_maturidade_publico(forcar: bool = Query(default=False)):
    return maturidade_semideuses.ranking_semideuses(forcar=forcar)


@router.get("/v1/semideuses/{app}/maturidade")
def semideus_maturidade_publico(app: str, forcar: bool = Query(default=False)):
    return _chamar_maturidade(app, forcar=forcar)


@router.get("/v1/admin/semideuses")
def semideuses_admin(_: str = Depends(auth.require_admin)):
    return semideuses.estado_completo()


@router.get("/v1/admin/semideuses/maturidade")
def semideuses_maturidade_admin(forcar: bool = Query(default=False), _: str = Depends(auth.require_admin)):
    return maturidade_semideuses.ranking_semideuses(forcar=forcar)


@router.post("/v1/admin/semideuses/maturidade/recalcular")
def semideuses_maturidade_recalcular(_: str = Depends(auth.require_admin)):
    maturidade_semideuses.limpar_cache()
    return maturidade_semideuses.ranking_semideuses(forcar=True)


@router.get("/v1/admin/semideuses/{app}/maturidade")
def semideus_maturidade_admin(app: str, forcar: bool = Query(default=False), _: str = Depends(auth.require_admin)):
    return _chamar_maturidade(app, forcar=forcar)


@router.get("/v1/admin/semideuses/{app}")
def semideus_detalhe(app: str, _: str = Depends(auth.require_admin)):
    return _chamar_detalhe(app)


@router.post("/v1/admin/semideuses/{app}/chat")
def semideus_chat(app: str, body: dict = Body(...), _: str = Depends(auth.require_admin)):
    return _chamar_chat(app, body)


@router.post("/v1/admin/semideuses/{app}/milagre")
def semideus_milagre(app: str, body: dict = Body(...), _: str = Depends(auth.require_admin)):
    return _chamar_milagre(app, body)


@router.post("/v1/admin/semideuses/{app}/limpar-chat")
def semideus_limpar_chat(app: str, _: str = Depends(auth.require_admin)):
    return _chamar_limpar(app)


@router.post("/v1/admin/semideuses/{app}/diagnosticar")
def semideus_diagnosticar(app: str, _: str = Depends(auth.require_admin)):
    return _chamar_diagnosticar(app)


@router.post("/v1/admin/semideuses/{app}/delegar-esteira")
def semideus_delegar_esteira_admin(app: str, body: dict = Body(...), _: str = Depends(auth.require_admin)):
    return _chamar_delegar_esteira(app, body)


# ======================= API por App (usada pelos endpoints `/semideus` de cada aplicação) =======================

@router.get("/v1/meu-semideus")
def meu_semideus(a: dict = Depends(auth.require_app)):
    return _chamar_detalhe(a["name"])


@router.get("/v1/meu-semideus/html", response_class=HTMLResponse)
def meu_semideus_html(
    api_base: str = Query(default="/api/semideus"),
    a: dict = Depends(auth.require_app),
):
    return HTMLResponse(
        semideuses.renderizar_pagina_semideus(a["name"], api_base=api_base),
        headers={"Cache-Control": "no-store"},
    )


@router.get("/v1/meu-semideus/widget.js")
def meu_semideus_widget(
    semideus_url: str = Query(default="/semideus"),
    api_base: str = Query(default="/api/semideus"),
    a: dict = Depends(auth.require_app),
):
    return Response(
        semideuses.renderizar_widget_semideus(a["name"], semideus_url=semideus_url, api_base=api_base),
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/v1/meu-semideus/chat")
def meu_semideus_chat(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _chamar_chat(a["name"], body)


@router.post("/v1/meu-semideus/milagre")
def meu_semideus_milagre(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _chamar_milagre(a["name"], body)


@router.post("/v1/meu-semideus/limpar-chat")
def meu_semideus_limpar_chat(a: dict = Depends(auth.require_app)):
    return _chamar_limpar(a["name"])


@router.post("/v1/meu-semideus/diagnosticar")
def meu_semideus_diagnosticar(a: dict = Depends(auth.require_app)):
    return _chamar_diagnosticar(a["name"])


@router.get("/v1/meu-semideus/maturidade")
def meu_semideus_maturidade(forcar: bool = Query(default=False), a: dict = Depends(auth.require_app)):
    return _chamar_maturidade(a["name"], forcar=forcar)


@router.post("/v1/meu-semideus/delegar-esteira")
def meu_semideus_delegar_esteira(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    return _chamar_delegar_esteira(a["name"], body)


# ======================= Endpoint do próprio Gateway (🏹 Quíron) =======================

@router.get("/semideus", response_class=HTMLResponse)
def gateway_semideus_pagina():
    return HTMLResponse(
        semideuses.renderizar_pagina_semideus("gateway", api_base="/api/semideus"),
        headers={"Cache-Control": "no-store"},
    )


@router.get("/api/semideus")
def gateway_semideus_detalhe():
    return _chamar_detalhe("gateway")


@router.post("/api/semideus/chat")
def gateway_semideus_chat(body: dict = Body(...)):
    return _chamar_chat("gateway", body)


@router.post("/api/semideus/milagre")
def gateway_semideus_milagre(body: dict = Body(...)):
    return _chamar_milagre("gateway", body)


@router.post("/api/semideus/limpar-chat")
def gateway_semideus_limpar():
    return _chamar_limpar("gateway")


@router.post("/api/semideus/diagnosticar")
def gateway_semideus_diagnosticar():
    return _chamar_diagnosticar("gateway")


@router.get("/api/semideus/maturidade")
def gateway_semideus_maturidade(forcar: bool = Query(default=False)):
    return _chamar_maturidade("gateway", forcar=forcar)


@router.post("/api/semideus/delegar-esteira")
def gateway_semideus_delegar_esteira(body: dict = Body(...)):
    return _chamar_delegar_esteira("gateway", body)
