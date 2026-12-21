"""Rotas FastAPI da 🌈 Íris — Mensageira Externa (Muse) & Fila Prioritária (`iris/prioridade-total`)."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import RedirectResponse

from . import auth, iris, iris_metricas, panteao

router = APIRouter()


@router.get("/iris")
def iris_redirect():
    return RedirectResponse(url="/#iris", status_code=307)


@router.get("/v1/iris")
def iris_publico():
    return iris.estado_completo()


@router.get("/v1/admin/iris")
def iris_admin(_: str = Depends(auth.require_admin)):
    return iris.estado_completo()


@router.get("/v1/iris/maturidade")
def iris_maturidade_publica(
    dimensao: str | None = Query(default=None),
    status: str | None = Query(default=None),
    forcar: bool = Query(default=False),
):
    res = iris_metricas.calcular_maturidade_iris(forcar=forcar, dimensao=dimensao, status=status)
    return {**res, "historico": iris_metricas.historico_iris(20)}


@router.get("/v1/admin/iris/maturidade")
def iris_maturidade_admin(
    dimensao: str | None = Query(default=None),
    status: str | None = Query(default=None),
    forcar: bool = Query(default=False),
    _: str = Depends(auth.require_admin),
):
    res = iris_metricas.calcular_maturidade_iris(forcar=forcar, dimensao=dimensao, status=status)
    return {**res, "historico": iris_metricas.historico_iris(30)}


@router.post("/v1/admin/iris/maturidade/recalcular")
def iris_maturidade_recalcular(_: str = Depends(auth.require_admin)):
    res = iris_metricas.calcular_maturidade_iris(forcar=True)
    return {**res, "historico": iris_metricas.historico_iris(30)}


@router.post("/v1/admin/iris/rodar")
def iris_rodar_agora(
    body: dict | None = Body(default=None),
    _: str = Depends(auth.require_admin),
):
    acionar = True if not isinstance(body, dict) else bool(body.get("acionar_odisseu", True))
    return iris.rodar_ciclo(acionar_odisseu=acionar)


@router.post("/v1/admin/iris/diagnosticar")
def iris_diagnosticar(_: str = Depends(auth.require_admin)):
    return iris.diagnosticar_com_ia()


@router.post("/v1/admin/iris/pausar")
def iris_pausar(body: dict | None = Body(default=None), _: str = Depends(auth.require_admin)):
    res = panteao.set_pausado(iris.AGENTE, True)
    return {"ok": True, "pausado": True, "registro": res}


@router.post("/v1/admin/iris/retomar")
def iris_retomar(_: str = Depends(auth.require_admin)):
    panteao.set_pausado(iris.AGENTE, False)
    return {"ok": True, "pausado": False}


@router.post("/v1/admin/iris/cards/{card_key}/reavaliar")
def iris_reavaliar_card(card_key: str, _: str = Depends(auth.require_admin)):
    return iris.reavaliar_card(card_key)
