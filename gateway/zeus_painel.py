"""Rotas do Zeus: as apps pedem prioridade e leem como pedir (Felipe, 22/12/2026)."""
from __future__ import annotations

import time

from fastapi import APIRouter, Body, Depends, HTTPException

from . import auth, db, zeus, zeus_aceite, zeus_codigo, zeus_haiku, zeus_pagina

router = APIRouter()


@router.get("/v1/zeus/pedido")
def como_pedir(_: dict = Depends(auth.require_app)):
    """Como pedir e as últimas decisões, com as medidas que o Haiku viu."""
    return {"como_pedir": zeus_haiku.COMO_PEDIR, "corpo": {"agente": "o `caller` das suas tarefas", "motivo": "texto"},
            "decisoes": db.kv_get(zeus_haiku.KV) or {}}


@router.post("/v1/zeus/pedido")
def pedir(body: dict = Body(...), a: dict = Depends(auth.require_app)):
    agente = str(body.get("agente") or a["name"]).strip().lower()
    if not a.get("admin") and agente != a["name"] and not db.one(
            "SELECT 1 AS ok FROM ai_tasks t JOIN ai_task_io io USING(task_id) WHERE t.app=? AND t.created_at>? "
            "AND (t.category=? OR io.meta LIKE ?) LIMIT 1",
            (a["name"], time.time() - 7 * 86400, agente, f'%"caller": "{agente}"%')):
        raise HTTPException(403, f"'{agente}' não é agente da app '{a['name']}'")
    if not a.get("admin") and zeus.APELIDOS.get(agente, agente) in {*zeus.APELIDOS.values()} - {a["name"]}:
        raise HTTPException(403, f"'{agente}' é agente do Gateway: ele pede por lá")
    try:
        return zeus_haiku.pedir(agente, str(body.get("motivo") or ""))
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/v1/zeus/pagina")
def pagina(_: str = Depends(auth.require_admin)):
    """A página do Zeus: medidas, decisões e o tabuleiro."""
    return zeus_pagina.pagina()


@router.post("/v1/zeus/codigo")
def sobre_o_codigo(body: dict = Body(...), _: str = Depends(auth.require_admin)):
    """Pergunta ao Zeus sobre o código."""
    pergunta = str(body.get("pergunta") or "").strip()
    if not pergunta:
        raise HTTPException(400, "faça uma pergunta")
    return zeus_codigo.perguntar(pergunta)



@router.get("/v1/admin/zeus/aceite")
def aceite(_: str = Depends(auth.require_admin)):
    """Os cards que o Zeus não aplicou e por quê."""
    return zeus_aceite.estado()


@router.post("/v1/admin/zeus/aceite/{key}/recusar")
def recusar(key: str, body: dict = Body(default={}), _: str = Depends(auth.require_admin)):
    try:
        return zeus_aceite.recusar(key, str(body.get("porque") or "")[:500])
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
