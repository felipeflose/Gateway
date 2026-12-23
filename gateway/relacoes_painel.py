"""Rota da aba Relações: quem depende de quem entre os agentes (gateway/relacoes.py)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from . import auth, relacoes

router = APIRouter()


@router.get("/v1/admin/relacoes")
def relacoes_dos_agentes(_: str = Depends(auth.require_admin)):
    return {"agentes": relacoes.agentes(), "mapa": relacoes.mapa()}
