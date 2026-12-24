"""🚪 A ronda que deixa o Jano autônomo: pede de novo a entrega que caiu à toa e apaga ramo já incorporado.

Não decide o que vai para a prod: só põe de volta na fila (quem julga é `jano.py`) e limpa nome de ramo.
"""
from __future__ import annotations

import time

from . import audit, db, jano

TENTATIVAS = 5


def _passageiro(h: dict) -> bool:
    return h.get("status") in ("qa_sujo", "sujo") or (h.get("status") == "revertido" and "não avançou" in h.get("motivo", ""))


def _ramos(*filtro) -> set[str]:
    return set(jano._git(jano.PROD, "branch", "--format=%(refname:short)", *filtro).stdout.split())


def refazer(historico: list[dict], agora: float | None = None) -> list[str]:
    agora = agora or time.time()
    seguidas: dict[str, list[dict]] = {}
    for h in historico:                                   # só a sequência de quedas desde o último outro resultado
        seguidas[h["ramo"]] = seguidas.get(h["ramo"], []) + [h] if _passageiro(h) else []
    pendentes, feitos = _ramos("--no-merged", "main"), []
    if jano.sdlc_prod().is_dir():
        da_esteira = jano._git(jano.sdlc_prod(), "branch", "--format=%(refname:short)", "--no-merged", "main")
        pendentes |= {"sdlc:" + r for r in da_esteira.stdout.split()}
    for ramo, quedas in seguidas.items():
        if not quedas or len(quedas) >= TENTATIVAS or ramo not in pendentes or agora - quedas[-1].get("quando", 0) > 86400:
            continue
        jano.pedir(ramo, ramo.split("/", 1)[1] if ramo.startswith("esteira/") else "")
        feitos.append(ramo)
    return feitos


def limpar(na_fila: set[str]) -> list[str]:
    """`git branch -d` recusa o que não entrou na main e o que está aberto numa cópia."""
    abertos = {e["key"] for e in (db.kv_get("sdlc_execucoes") or []) if e.get("status") == "aprovado"}
    fora = {"main", "qa"} | na_fila | {f"esteira/{k}" for k in abertos}      # card aprovado ainda precisa do ramo
    apagados = []
    for ramo in sorted(_ramos("--merged", "main") - fora):
        sha = jano._git(jano.PROD, "rev-parse", "--short", f"refs/heads/{ramo}").stdout.strip()
        if sha and jano._git(jano.PROD, "branch", "-d", ramo).returncode == 0:
            apagados.append(ramo)
            audit.record("jano", "ramo_apagado", target=f"{ramo}@{sha}", status="ok")
    return apagados
