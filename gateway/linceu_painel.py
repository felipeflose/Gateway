"""Rotas do 🔦 Linceu: a página, o que ela mostra e a pergunta ao Zeus (gateway/linceu.py roda fora do Gateway)."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Body, Depends
from fastapi.responses import FileResponse

from . import auth, linceu, zeus_porta

router = APIRouter()
PAGINA = Path(__file__).parent / "static" / "linceu.html"


@router.get("/linceu", include_in_schema=False)
def pagina():
    return FileResponse(PAGINA)


@router.get("/v1/linceu")
def estado():
    return linceu.estado_completo()


@router.post("/v1/admin/linceu/pode")
def pode(body: dict = Body(...), _: str = Depends(auth.require_admin)):
    return {"pode": zeus_porta.pode("linceu", str(body.get("pergunta") or "")[:300])}
