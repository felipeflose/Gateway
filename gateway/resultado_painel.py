"""Rotas das métricas de resultado: leitura (painel e Íris) e recálculo pelo admin."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from . import auth, resultado

router = APIRouter()


@router.get("/v1/resultados")
def resultados_publico():
    return resultado.estado()


@router.get("/v1/admin/resultados")
def resultados_admin(_: str = Depends(auth.require_admin)):
    return resultado.estado()


@router.post("/v1/admin/resultados/recalcular")
def resultados_recalcular(_: str = Depends(auth.require_admin)):
    resultado.rodar()
    return resultado.estado()


@router.get("/v1/resultados/{app}")
def resultados_app(app: str):
    r = resultado.estado()
    grupo = next((g for g in r["semideuses"] if g["app"] == app), None)
    if not grupo:
        raise HTTPException(404, f"semideus '{app}' não tem métricas de resultado")
    return {"calculado_em": r["calculado_em"], **grupo}
