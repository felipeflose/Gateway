"""Reinicia o Gateway só quando ele estiver ocioso (GET /v1/admin/ocioso) e confere as rotas logo depois.

    .venv/bin/python scripts/reiniciar_ocioso.py            # espera até 30 min por um momento ocioso

O token admin é lido do .env e nunca impresso. Não reinicia se não ficar ocioso no prazo.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests  # noqa: E402

from gateway import config  # noqa: E402

BASE = "http://127.0.0.1:3050"
ROTAS = ("/v1/admin/ocioso", "/v1/apps", "/v1/ai/status", "/v1/ai/nao-rodam", "/v1/jira/fontes",
         "/v1/catalog/om/system/version")


def pode_reiniciar(resposta: dict, esperou_s: float) -> bool:
    """Ocioso, ou só tarefa na fila há 2 min: ela mora no banco e volta. O que está rodando sempre termina."""
    if resposta.get("ocioso"):
        return True
    motivos = resposta.get("motivos") or []
    return bool(motivos) and esperou_s >= 120 and all("na fila" in m for m in motivos)


def pode_pausar(resposta: dict, esperou_s: float) -> bool:
    """Só a IA segura há 2 min: pausa a fila (o que roda termina, nada novo começa)."""
    motivos = resposta.get("motivos") or []
    return bool(motivos) and esperou_s >= 120 and all("de IA" in m for m in motivos)


def _fila(acao: str, h: dict) -> None:
    try:
        requests.post(f"{BASE}/v1/ai/admin/{acao}", headers=h, json={}, timeout=10)
    except Exception:  # noqa: BLE001
        pass


def _codigo(rota: str, h: dict) -> int:
    try:
        return requests.get(BASE + rota, headers=h, timeout=15).status_code
    except Exception:  # noqa: BLE001
        return 0


def main(prazo_s: float = 1800) -> int:
    h = {"Authorization": "Bearer " + config.env("ADMIN_TOKEN")}
    inicio = time.time()
    fim = inicio + prazo_s
    pausei = False
    while time.time() < fim:
        try:
            resposta = requests.get(BASE + "/v1/admin/ocioso", headers=h, timeout=5).json()
            if pode_reiniciar(resposta, time.time() - inicio):
                break
            if not pausei and pode_pausar(resposta, time.time() - inicio):
                _fila("pause", h)
                pausei = True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1)
    else:
        if pausei:
            _fila("resume", h)
        print("não ficou ocioso no prazo; não reiniciei")
        return 1
    antes = {rota: _codigo(rota, h) for rota in ROTAS}     # o que já estava fora (ex.: OpenMetadata) não é culpa nossa
    subprocess.run(["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/com.flose.gateway"], check=True)
    print("reiniciado ocioso", time.strftime("%H:%M:%S"))
    for _ in range(60):
        try:
            print(requests.get(BASE + "/health", timeout=3).text)
            break
        except Exception:  # noqa: BLE001
            time.sleep(1)
    time.sleep(5)
    ok = True
    for rota in ROTAS:
        code = _codigo(rota, h)
        ok &= code == 200 or antes[rota] != 200
        print(rota, code, "" if code == 200 or antes[rota] == 200 else f"(já respondia {antes[rota]} antes)")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
