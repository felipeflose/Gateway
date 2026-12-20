"""Rotas do 💪 Hércules (gateway/hercules.py): estado para a aba e o botão de trabalhar agora."""
from __future__ import annotations

import fcntl
import subprocess

from fastapi import APIRouter, Depends

from . import auth, hercules, iolau

router = APIRouter()


@router.get("/v1/admin/hercules")
def hercules_estado(_: str = Depends(auth.require_admin)):
    return hercules.estado()


def _lock_ocupado(lock_path) -> bool:
    hercules.OBRA.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fh, fcntl.LOCK_UN)
            return False
        except BlockingIOError:
            return True


@router.post("/v1/admin/hercules/rodar")
def hercules_rodar(_: str = Depends(auth.require_admin)):
    """Um trabalho agora. Roda em processo SEPARADO: o trabalho reinicia o Gateway, e uma thread daqui morreria junto."""
    if _lock_ocupado(hercules.LOCK):
        return {"ok": False, "error": "o Hércules já está trabalhando"}
    st = hercules.estado()
    if not st["proximo"] and not any(t["status"] == "esperando" for t in st["trabalhos"]):
        return {"ok": False, "error": "nenhum trabalho: o Tártaro está vazio ou tudo já foi tentado hoje"}
    log = open(hercules.ROOT / "logs" / "hercules.log", "a")
    subprocess.Popen([str(hercules.PY), "-m", "gateway.hercules"], cwd=str(hercules.ROOT), stdout=log, stderr=log,
                     start_new_session=True)
    return {"ok": True, "familia": st["proximo"]}


@router.post("/v1/admin/hercules/iolau/rodar")
def iolau_rodar(_: str = Depends(auth.require_admin)):
    """Chama o 🛡️ Iolau agora em processo separado para destravar o Hércules."""
    if _lock_ocupado(iolau.LOCK):
        return {"ok": False, "error": "o Iolau já está trabalhando"}
    log = open(hercules.ROOT / "logs" / "iolau.log", "a")
    subprocess.Popen([str(hercules.PY), "-m", "gateway.iolau", "--forcar"], cwd=str(hercules.ROOT),
                     stdout=log, stderr=log, start_new_session=True)
    return {"ok": True}
