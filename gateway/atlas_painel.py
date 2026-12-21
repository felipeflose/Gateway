"""Rotas FastAPI do agente Atlas (sustentação e melhoria da esteira SDLC)."""
from __future__ import annotations

import threading

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from . import atlas, auth

router = APIRouter()


@router.get("/v1/atlas")
def atlas_publico():
    return atlas.estado_completo()


@router.get("/v1/admin/atlas")
def atlas_admin(_: str = Depends(auth.require_admin)):
    return atlas.estado_completo()


@router.post("/v1/admin/atlas/rodar")
def atlas_rodar(
    sync: bool = Query(default=False),
    forcar: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    if sync:
        return atlas.rodar_ciclo(forcar=forcar)
    if atlas._lock.locked():
        return {"ok": True, "status": "ja_rodando"}
    threading.Thread(
        target=atlas.rodar_ciclo,
        kwargs={"forcar": forcar},
        name="atlas-rodar-manual",
        daemon=True,
    ).start()
    return {"ok": True, "status": "iniciado"}


@router.post("/v1/admin/atlas/melhorias")
def atlas_melhorias(
    sync: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    if sync:
        return atlas.analisar_melhorias()
    threading.Thread(
        target=atlas.analisar_melhorias,
        name="atlas-melhorias",
        daemon=True,
    ).start()
    return {"ok": True, "status": "iniciado"}


@router.post("/v1/admin/atlas/pausar")
def atlas_pausar(_: str = Depends(auth.require_admin)):
    return atlas.set_pausado(True)


@router.post("/v1/admin/atlas/retomar")
def atlas_retomar(_: str = Depends(auth.require_admin)):
    return atlas.set_pausado(False)


@router.post("/v1/admin/atlas/ocorrencias/{erro_id}/resolver")
def atlas_resolver(
    erro_id: str,
    body: dict | None = Body(default=None),  # noqa: B008
    _: str = Depends(auth.require_admin),
):
    novo = (body or {}).get("status", "resolvido")
    res = atlas.resolver_ocorrencia(erro_id, novo_status=novo)
    if not res.get("ok"):
        raise HTTPException(404 if "encontrada" in res.get("error", "") else 400, res.get("error"))
    return res


@router.post("/v1/admin/atlas/ocorrencias/{erro_id}/delegar")
def atlas_delegar_ocorrencia(
    erro_id: str,
    _: str = Depends(auth.require_admin),
):
    res = atlas.delegar_ocorrencia(erro_id)
    if not res.get("ok"):
        raise HTTPException(404, res.get("error"))
    return res


@router.get("/v1/atlas/metricas")
def atlas_metricas_publico():
    return atlas.metricas_controle()


@router.get("/v1/admin/atlas/metricas")
def atlas_metricas_admin(_: str = Depends(auth.require_admin)):
    return atlas.metricas_controle()


@router.post("/v1/admin/atlas/sanear")
def atlas_sanear(_: str = Depends(auth.require_admin)):
    return atlas.sanear_obsoletas()


@router.get("/v1/atlas/delegacoes")
def atlas_delegacoes_publico(
    status: str | None = Query(default=None),
    origem: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    return {"delegacoes": atlas.listar_delegacoes(status=status, limit=limit, origem=origem)}


@router.get("/v1/admin/atlas/delegacoes")
def atlas_delegacoes_admin(
    status: str | None = Query(default=None),
    origem: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _: str = Depends(auth.require_admin),
):
    return {"delegacoes": atlas.listar_delegacoes(status=status, limit=limit, origem=origem)}


@router.post("/v1/admin/atlas/delegacoes")
def atlas_delegacoes_criar(
    body: dict = Body(...),  # noqa: B008
    _: str = Depends(auth.require_admin),
):
    if not body.get("alvo") or not body.get("titulo") or not body.get("acao_pedida"):
        raise HTTPException(400, "alvo, titulo e acao_pedida são obrigatórios")
    return atlas.criar_delegacao(
        alvo=str(body["alvo"]),
        titulo=str(body["titulo"]),
        acao_pedida=str(body["acao_pedida"]),
        contexto=str(body.get("contexto") or ""),
        prioridade=str(body.get("prioridade") or "media"),
        app=body.get("app"),
        erro_id=body.get("erro_id"),
        arquivos_sugeridos=str(body.get("arquivos_sugeridos") or ""),
    )


@router.post("/v1/admin/atlas/delegacoes/{delegacao_id}")
def atlas_delegacoes_atualizar(
    delegacao_id: str,
    body: dict = Body(...),  # noqa: B008
    _: str = Depends(auth.require_admin),
):
    res = atlas.atualizar_delegacao(
        delegacao_id,
        status=str(body.get("status") or ""),
        resolucao=str(body.get("resolucao") or ""),
    )
    if not res.get("ok"):
        raise HTTPException(404 if "encontrada" in res.get("error", "") else 400, res.get("error"))
    return res
