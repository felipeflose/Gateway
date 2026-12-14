"""Rotas FastAPI unificadas do Panteão (7 Guardiões N1 + 7 Parceiros N2)."""
from __future__ import annotations

import threading

from fastapi import APIRouter, Depends, HTTPException, Query

from . import argos, atlas, auth, cerbero, egide, hermes, hestia, mnemosine, nemesis, odisseu, panteao, prometeu

router = APIRouter()

_MODULOS = {
    "cerbero": cerbero,
    "odisseu": odisseu,
    "atlas": atlas,
    "hestia": hestia,
    "egide": egide,
    "hermes": hermes,
    "prometeu": prometeu,
    "argos": argos,
    "mnemosine": mnemosine,
    "nemesis": nemesis,
}


def _mod(agente: str):
    m = _MODULOS.get(agente)
    if not m:
        raise HTTPException(404, f"agente '{agente}' não existe no Panteão")
    return m


@router.get("/v1/panteao")
def panteao_publico():
    return panteao.estado_completo_panteao()


@router.get("/v1/admin/panteao")
def panteao_admin(_: str = Depends(auth.require_admin)):
    return panteao.estado_completo_panteao()


@router.get("/v1/panteao/{agente}")
def agente_publico(agente: str):
    return _mod(agente).estado_completo()


@router.get("/v1/admin/panteao/{agente}")
def agente_admin(agente: str, _: str = Depends(auth.require_admin)):
    return _mod(agente).estado_completo()


@router.post("/v1/admin/panteao/{agente}/rodar")
def agente_rodar(
    agente: str,
    sync: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    m = _mod(agente)
    if sync:
        return m.rodar_ciclo()
    threading.Thread(target=m.rodar_ciclo, name=f"{agente}-rodar-manual", daemon=True).start()
    return {"ok": True, "agente": agente, "status": "iniciado"}


@router.post("/v1/admin/panteao/{agente}/diagnosticar")
def agente_diagnosticar(
    agente: str,
    sync: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    m = _mod(agente)
    fn = getattr(m, "diagnosticar_com_ia", None) or getattr(m, "analisar_melhorias", None)
    if not fn:
        raise HTTPException(400, f"{agente} não possui diagnóstico IA dedicado")
    if sync:
        return fn()
    threading.Thread(target=fn, name=f"{agente}-diag-ia", daemon=True).start()
    return {"ok": True, "agente": agente, "status": "iniciado"}


@router.post("/v1/admin/panteao/{agente}/pausar")
def agente_pausar(agente: str, _: str = Depends(auth.require_admin)):
    _mod(agente)
    if agente in ("atlas", "cerbero", "odisseu"):
        return _MODULOS[agente].set_pausado(True)
    return panteao.set_pausado(agente, True)


@router.post("/v1/admin/panteao/{agente}/retomar")
def agente_retomar(agente: str, _: str = Depends(auth.require_admin)):
    _mod(agente)
    if agente in ("atlas", "cerbero", "odisseu"):
        return _MODULOS[agente].set_pausado(False)
    return panteao.set_pausado(agente, False)
