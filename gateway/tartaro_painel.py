"""Rotas FastAPI do 🌋 Tártaro (Erros + 700 Métricas + Dossiê LLMs) & Enxoval (N1 -> N2 agy -> N3 claude-code)."""
from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse

from . import auth, enxoval, tartaro, tartaro_metricas

router = APIRouter()


@router.get("/tartaro")
def tartaro_redirect():
    return RedirectResponse(url="/#tartaro", status_code=307)


@router.get("/v1/tartaro")
def tartaro_publico():
    return tartaro.resumo_tartaro()


@router.get("/v1/admin/tartaro")
def tartaro_admin(_: str = Depends(auth.require_admin)):
    return tartaro.resumo_tartaro()


@router.get("/v1/tartaro/erros")
def tartaro_listar_erros(
    categoria: str | None = None,
    modelo: str | None = None,
    agente: str | None = None,
    app: str | None = None,
    status: str | None = None,
    severidade: str | None = None,
    origem: str | None = None,
    q: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
):
    erros = tartaro.listar_erros(
        categoria=categoria,
        modelo=modelo,
        agente=agente,
        app=app,
        status=status,
        severidade=severidade,
        origem=origem,
        q=q,
        limit=limit,
    )
    return {"total": len(erros), "erros": erros}


@router.get("/v1/tartaro/erros/{erro_id}")
def tartaro_detalhe_erro(erro_id: str):
    item = tartaro.obter_erro(erro_id)
    if not item:
        raise HTTPException(404, "erro não encontrado no Tártaro")
    return item


@router.post("/v1/admin/tartaro/erros/{erro_id}/resolver")
def tartaro_resolver_erro(
    erro_id: str,
    body: dict | None = Body(default=None),
    _: str = Depends(auth.require_admin),
):
    r = tartaro.resolver_erro(erro_id, str((body or {}).get("resolucao") or ""))
    if not r.get("ok"):
        raise HTTPException(404, r.get("error") or "erro não encontrado no Tártaro")
    tartaro_metricas.limpar_cache()
    return r


@router.post("/v1/admin/tartaro/modelos/{model:path}/reabilitar")
def tartaro_reabilitar_modelo(
    model: str,
    _: str = Depends(auth.require_admin),
):
    r = tartaro.reabilitar_modelo(model)
    if not r.get("ok"):
        raise HTTPException(404, r.get("error") or "modelo não encontrado no Tártaro")
    tartaro.gerar_documento_tartaro_llms()
    tartaro_metricas.limpar_cache()
    return r


@router.post("/v1/admin/tartaro/sincronizar")
def tartaro_sincronizar(
    limite: int = Query(default=1200, ge=50, le=5000),
    _: str = Depends(auth.require_admin),
):
    r = tartaro.sincronizar_historico(limite=limite)
    doc = tartaro.gerar_documento_tartaro_llms()
    tartaro_metricas.limpar_cache()
    return {**r, "documento": doc}


@router.get("/v1/tartaro/metricas")
def tartaro_metricas_publico(
    forcar: bool = Query(default=False),
    incluir_metricas: bool = Query(default=True),
    dominio: str | None = None,
    status: str | None = None,
):
    if not forcar and not dominio and not status:
        salvas = tartaro_metricas.obter_metricas_tartaro_salvas(max_age_s=3600.0)
        if salvas is not None:
            if not incluir_metricas:
                salvas = {k: v for k, v in salvas.items() if k != "metricas"}
            return salvas
    return tartaro_metricas.calcular_metricas_tartaro(
        forcar=forcar, incluir_metricas=incluir_metricas, dominio=dominio, status=status,
    )


@router.get("/v1/admin/tartaro/metricas")
def tartaro_metricas_admin(
    forcar: bool = Query(default=False),
    incluir_metricas: bool = Query(default=True),
    dominio: str | None = None,
    status: str | None = None,
    _: str = Depends(auth.require_admin),
):
    return tartaro_metricas.calcular_metricas_tartaro(
        forcar=forcar, incluir_metricas=incluir_metricas, dominio=dominio, status=status,
    )


@router.get("/v1/tartaro/contexto-llms")
def tartaro_contexto_llms(dias: int = Query(default=30, ge=1, le=90)):
    return tartaro.dossie_llms(dias=dias)


@router.get("/v1/tartaro/contexto-llms/{agente}")
def tartaro_contexto_agente(agente: str, modelo: str | None = None):
    return {
        "agente": agente,
        "modelo": modelo,
        "bloco_contexto": tartaro.contexto_llms_para_agente(agente, modelo_atual=modelo),
    }


# ======================= Enxoval & Cadeia N1 -> N2 (agy) -> N3 (claude-code) =======================

@router.get("/v1/enxoval")
def enxoval_publico():
    return enxoval.resumo_enxoval()


@router.get("/v1/admin/enxoval")
def enxoval_admin(_: str = Depends(auth.require_admin)):
    return enxoval.resumo_enxoval()


@router.get("/v1/enxoval/{agente}")
def enxoval_ficha(agente: str):
    ficha = enxoval.ficha_agente(agente)
    if not ficha:
        raise HTTPException(404, f"agente '{agente}' não encontrado no Enxoval")
    return ficha


@router.get("/v1/n3/escalonamentos")
def n3_listar_publico(
    status: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
):
    return {"escalonamentos": enxoval.listar_escalonamentos_n3(status=status, limit=limit), "status_runner": enxoval.status_n3_claude()}


@router.get("/v1/admin/n3/escalonamentos")
def n3_listar_admin(
    status: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    _: str = Depends(auth.require_admin),
):
    return {"escalonamentos": enxoval.listar_escalonamentos_n3(status=status, limit=limit), "status_runner": enxoval.status_n3_claude()}


@router.post("/v1/admin/n3/escalonar")
def n3_escalonar(body: dict = Body(...), _: str = Depends(auth.require_admin)):
    try:
        return enxoval.escalar_para_n3(
            delegacao_id=str(body.get("delegacao_id") or ""),
            solicitante_nivel=str(body.get("solicitante_nivel") or ""),
            solicitante_executor=str(body.get("solicitante_executor") or ""),
            motivo_escalonamento=str(body.get("motivo_escalonamento") or ""),
            tentativas_n2=str(body.get("tentativas_n2") or ""),
            titulo=body.get("titulo"),
            erro_id=body.get("erro_id"),
            dossie_erro=str(body.get("dossie_erro") or ""),
        )
    except PermissionError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/v1/admin/n3/escalonamentos/{escalonamento_id}")
def n3_atualizar(escalonamento_id: str, body: dict = Body(...), _: str = Depends(auth.require_admin)):
    r = enxoval.atualizar_escalonamento_n3(
        escalonamento_id,
        str(body.get("status") or ""),
        str(body.get("resolucao_n3") or ""),
    )
    if not r.get("ok"):
        raise HTTPException(400, r.get("error") or "falha ao atualizar escalonamento N3")
    return r


@router.post("/v1/admin/n3/chamar")
def n3_chamar(forcar: bool = Query(default=False), _: str = Depends(auth.require_admin)):
    return enxoval.chamar_n3_agora(forcar=forcar)
