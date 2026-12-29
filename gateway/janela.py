"""Janela de subida (Felipe, 25/12/2026): a cada hora as entregas sobem; quem trabalha só começa o que cabe antes.

A janela abre na hora cheia e fica aberta por JANELA_LARGURA_S. O Jano só leva a fila com ela aberta. Esteira e Atlas
perguntam `cabe(nome)`: o tempo que precisam (p90 das últimas rodadas) tem que caber até a próxima janela.
O que já começou termina: o reinício espera `ocupado()` esvaziar (scripts/reiniciar_ocioso.py).
JANELA_INTERVALO_S=0 desliga.
"""
from __future__ import annotations

import os
import time

from . import db

KV = "janela_duracoes"
PADRAO_S = 1200      # sem histórico (modelos locais)
PADRAO_AGY_S = 240   # sem histórico no modo calor (agy ~1-4 min/card)
MINIMO_S = 60        # rodada curta é rodada sem trabalho: não entra na conta
_ativos: dict[str, float] = {}
ESTEIRA_ESPERA_VAO = False   # Felipe, 29/12/2026: a esteira só segura o próximo card se o Jano tem o que subir agora


def _chave_duracao(nome: str) -> str:
    if nome == "esteira":
        try:
            from . import talos_calor
            if talos_calor.ativo():
                return "esteira_agy"
        except Exception:  # noqa: BLE001
            pass
    return nome


def intervalo() -> int:
    return int(os.environ.get("JANELA_INTERVALO_S", "3600"))


def largura() -> int:
    return int(os.environ.get("JANELA_LARGURA_S", "900"))


def aberta(agora: float | None = None) -> bool:
    agora = time.time() if agora is None else agora
    return not intervalo() or agora % intervalo() < largura()


def proxima(agora: float | None = None) -> float:
    agora = time.time() if agora is None else agora
    return (agora // intervalo() + 1) * intervalo() if intervalo() else agora


def agenda(agora: float | None = None, quantas: int = 6) -> dict:
    """Os horários combinados, para a tela: a janela de agora (se aberta) e as próximas."""
    agora = time.time() if agora is None else agora
    if not intervalo():
        return {"ligada": False, "aberta": True, "horarios": []}
    primeira = agora // intervalo() * intervalo() if aberta(agora) else proxima(agora)
    return {"ligada": True, "aberta": aberta(agora), "ocupado": ocupado(),
            "horarios": [{"abre": primeira + i * intervalo(), "fecha": primeira + i * intervalo() + largura()}
                         for i in range(quantas)]}


def prevista(nome: str) -> float:
    chave = _chave_duracao(nome)
    d = sorted((db.kv_get(KV) or {}).get(chave) or [])
    padrao = PADRAO_AGY_S if chave == "esteira_agy" else PADRAO_S
    return d[int(0.9 * (len(d) - 1) + 0.5)] if d else padrao


def registrar(nome: str, segundos: float) -> None:
    if segundos < MINIMO_S:
        return
    chave = _chave_duracao(nome)
    todas = db.kv_get(KV) or {}
    todas[chave] = (todas.get(chave, []) + [round(segundos)])[-20:]
    db.kv_set(KV, todas)


def _jano_tem_fila() -> bool:
    from . import jano
    return any((jano._pasta() / "fila").glob("*.json"))


def cabe(nome: str, agora: float | None = None) -> bool:
    """Trabalho maior que o vão inteiro começa logo depois da janela; senão nunca começaria."""
    agora = time.time() if agora is None else agora
    if not intervalo():
        return True
    if nome == "esteira" and not ESTEIRA_ESPERA_VAO:
        return not (aberta(agora) and _jano_tem_fila())
    if aberta(agora):
        return False
    return proxima(agora) - agora >= min(prevista(nome), intervalo() - largura() - 120)


def ocupado() -> list[str]:
    return sorted(_ativos)


def guardar(nome: str, fn, pulado=None):
    """`fn` que só começa se couber, aparece em `ocupado()` enquanto roda e anota quanto levou."""
    def guardada(*a, **k):
        if not cabe(nome):
            return pulado
        inicio = _ativos[nome] = time.time()
        try:
            return fn(*a, **k)
        finally:
            _ativos.pop(nome, None)
            registrar(nome, time.time() - inicio)
    return guardada
