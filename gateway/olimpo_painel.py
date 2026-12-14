"""Rotas FastAPI do 👑 Olimpo — Agente Master Orquestrador (Painel do Gateway + OpenBot)."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException

from . import arsenal, auth, olimpo

router = APIRouter()


@router.get("/v1/olimpo/status")
def olimpo_status_publico():
    """Panorama ao vivo de todo o ecossistema (10 Guardiões, 5 Semideuses, 6 SLOs da fila, Arsenal e DORA)."""
    return olimpo.resumo_executivo()


@router.get("/v1/arsenal")
def arsenal_publico():
    """Inventário de Armas (LLMs locais classificadas por parâmetros) e titular escolhido pelo Prometeu."""
    return arsenal.inventario_arsenal()


@router.get("/v1/admin/olimpo")
def olimpo_admin(_: str = Depends(auth.require_admin)):
    return {
        "status": olimpo.resumo_executivo(),
        "historico": olimpo.historico(limit=30),
    }


@router.post("/v1/admin/olimpo/comando")
def olimpo_comando(body: dict = Body(...), _: str = Depends(auth.require_admin)):
    mensagem = str((body or {}).get("mensagem") or "")
    canal = str((body or {}).get("canal") or "painel")
    usar_llm = bool((body or {}).get("usar_llm", True))
    try:
        return olimpo.executar_pedido(mensagem, canal=canal, usar_llm=usar_llm)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/v1/admin/olimpo/limpar-chat")
def olimpo_limpar(_: str = Depends(auth.require_admin)):
    return olimpo.limpar_chat()
