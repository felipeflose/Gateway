"""Rotas FastAPI do agente Odisseu (refinador de cards do Jira para a esteira SDLC)."""
from __future__ import annotations

import threading

from fastapi import APIRouter, Depends, Query

from . import auth, odisseu

router = APIRouter()


@router.get("/v1/odisseu")
def odisseu_publico():
    return odisseu.estado_completo()


@router.get("/v1/admin/odisseu")
def odisseu_admin(_: str = Depends(auth.require_admin)):
    return odisseu.estado_completo()


@router.post("/v1/admin/odisseu/rodar")
def odisseu_rodar(
    sync: bool = Query(default=False),
    forcar: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    if sync:
        return odisseu.rodar_ciclo(forcar=forcar)
    if odisseu._lock.locked():
        return {"ok": True, "status": "ja_rodando"}
    threading.Thread(
        target=odisseu.rodar_ciclo,
        kwargs={"forcar": forcar},
        name="odisseu-rodar-manual",
        daemon=True,
    ).start()
    return {"ok": True, "status": "iniciado"}


@router.post("/v1/admin/odisseu/pausar")
def odisseu_pausar(_: str = Depends(auth.require_admin)):
    return odisseu.set_pausado(True)


@router.post("/v1/admin/odisseu/retomar")
def odisseu_retomar(_: str = Depends(auth.require_admin)):
    return odisseu.set_pausado(False)


@router.post("/v1/admin/odisseu/cards/{card_key}/reavaliar")
def odisseu_reavaliar(card_key: str, _: str = Depends(auth.require_admin)):
    return odisseu.reavaliar_card(card_key)
