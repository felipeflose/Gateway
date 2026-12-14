"""Rotas FastAPI unificadas do Panteão (12 Guardiões N1 + 12 Parceiros N2) + Arquitetura + Bancos + N2 Offline."""
from __future__ import annotations

import re
import threading

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from . import argos, arquimedes, atlas, auth, cerbero, dba, demeter, egide, hermes, hestia, mnemosine, nemesis, odisseu, panteao, prometeu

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
    "arquimedes": arquimedes,
    "demeter": demeter,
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


@router.get("/v1/arquitetura")
def arquitetura_publico():
    return arquimedes.mapa_arquitetura()


@router.get("/v1/admin/arquitetura")
def arquitetura_admin(_: str = Depends(auth.require_admin)):
    return arquimedes.mapa_arquitetura()


@router.get("/v1/panteao/n2-status")
def n2_status_publico():
    return arquimedes.status_n2_offline()


@router.post("/v1/admin/panteao/chamar-n2")
def chamar_n2_admin(forcar: bool = Query(default=False), _: str = Depends(auth.require_admin)):
    return arquimedes.chamar_n2_agora(forcar=forcar)


@router.get("/v1/bancos/resumo")
def bancos_resumo_publico():
    return demeter.coletar_saude()


@router.get("/v1/admin/bancos/resumo")
def bancos_resumo_admin(_: str = Depends(auth.require_admin)):
    return demeter.coletar_saude()


@router.post("/v1/admin/bancos/auditar-todos")
def bancos_auditar_todos(sync: bool = Query(default=False), _: str = Depends(auth.require_admin)):
    if sync:
        return dba.rodar()
    threading.Thread(target=dba.rodar, name="dba-auditar-todos", daemon=True).start()
    return {"ok": True, "status": "iniciado"}


@router.get("/v1/admin/bancos/{banco}/diagrama.svg")
def bancos_diagrama_svg(banco: str, _: str = Depends(auth.require_admin)):
    if not re.fullmatch(r"[a-zA-Z0-9_]+", banco):
        raise HTTPException(400, "nome de banco inválido")
    arq = (dba.DIAGRAMAS / f"{banco}.svg").resolve()
    raiz = dba.DIAGRAMAS.resolve()
    if not str(arq).startswith(str(raiz) + "/") or not arq.is_file():
        raise HTTPException(404, f"diagrama SVG ainda não gerado para '{banco}'")
    return Response(content=arq.read_text(encoding="utf-8"), media_type="image/svg+xml")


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
