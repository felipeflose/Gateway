"""Rotas do ⚕️ Templo de Asclépio: Asclépio, Palamedes e Mentor curam o manual (.md) de quem mais erra (gateway/cura.py)."""
from __future__ import annotations

import threading
import time

from fastapi import APIRouter, Depends, HTTPException

from . import auth, cura, procs

router = APIRouter()
_rodando = threading.Lock()


@router.get("/v1/admin/cura")
def cura_estado(_: str = Depends(auth.require_admin)):
    return cura.estado()


@router.post("/v1/admin/cura/rodar")
def cura_rodar(_: str = Depends(auth.require_admin)):
    """Chama os três agora (o launchd chama todo dia às 14:30). Leva minutos: roda em outro processo."""
    ate = cura.sem_cota_ate()
    if ate and not cura.nvidia.disponivel():                 # a NVIDIA é o motor principal; o agy, a reserva
        return {"ok": False, "error": f"o agy está sem cota até {time.strftime('%d/%m %H:%M', time.localtime(ate))}"}
    st = cura.estado()
    if st["andamento"] or _rodando.locked():
        return {"ok": False, "error": "já tem uma consulta em andamento"}
    if not st["proximo"]:
        return {"ok": False, "error": "nenhum paciente: ninguém com problema ou todos já tratados hoje"}

    # pelo launchd, em processo próprio: reiniciar o Gateway não mata a consulta no meio (22/12/2026)
    with _rodando:
        code, out = procs._run(["launchctl", "kickstart", f"gui/{procs.UID}/com.flose.gateway-cura"])
    if code != 0:
        return {"ok": False, "error": f"o launchd não iniciou a consulta: {out.strip()[:200]}"}
    return {"ok": True, "paciente": st["proximo"]["agente"]}


@router.get("/v1/admin/cura/{cura_id}")
def cura_manuais(cura_id: str, _: str = Depends(auth.require_admin)):
    r = cura.manuais(cura_id)
    if not r:
        raise HTTPException(404, "cura não encontrada")
    return r
