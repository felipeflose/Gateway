"""As medidas que o Zeus olha antes de dar prioridade (Felipe, 22/12/2026: "precisa ter métricas para Zeus dar a prioridade").

Só leitura e só contas: quem decide é o Haiku (`zeus_haiku`). Medida que falhar vira None, e o pedido segue.
"""
from __future__ import annotations

import json
import logging
import time

from . import db, zeus

log = logging.getLogger("gateway.zeus_metricas")
DIA = 86400.0
APP_DOS_VIDEOS = "falador"


def _fila(agente: str, agora: float) -> dict:
    """Tarefas das últimas 24 h, do agente e dos vídeos, mais o que espera agora."""
    linhas = db.query("SELECT t.app, t.category, t.status, t.error, t.created_at, t.started_at, io.meta FROM ai_tasks t "
                      "LEFT JOIN ai_task_io io USING(task_id) WHERE t.created_at>? OR t.status='queued'", (agora - DIA,))
    dele, videos, inv, esperando = [], [], [], []
    for r in linhas:
        try:
            quem = (json.loads(r["meta"] or "{}") or {}).get("caller")
        except Exception:
            quem = None
        if r["status"] == "queued":
            esperando.append(r)
        if zeus.agente_de(r["app"], r["category"], quem) == agente:
            dele.append(r)
        if r["app"] == APP_DOS_VIDEOS:
            videos.append(r)
        if r["app"] == "investigador":
            inv.append(r)

    def parado(rs: list) -> tuple[int, int]:
        idades = [agora - r["created_at"] for r in rs if r["status"] == "queued"]
        return len(idades), round(max(idades, default=0))

    esperas = [r["started_at"] - r["created_at"] for r in dele if r["started_at"]]
    n, mais_velha = parado(dele)
    nv, video_velho = parado(videos)
    ni, inv_velho = parado(inv)
    return {
        "tarefas_do_agente_esperando": n,
        "espera_da_mais_antiga_s": mais_velha,
        "espera_media_24h_s": round(sum(esperas) / len(esperas)) if esperas else 0,
        "concluidas_24h": sum(r["status"] == "completed" for r in dele),
        "falhas_24h": sum(r["status"] == "failed" and not zeus.eh_erro_infra(r.get("error")) for r in dele),
        "fila_toda_esperando": len(esperando),
        "videos_esperando": nv,
        "video_mais_antigo_s": video_velho,
        "investigador_esperando": ni,
        "investigador_mais_antigo_s": inv_velho,
    }


def _placar(agente: str) -> dict:
    p = zeus.placar().get(agente) or {}
    return {"reclamacoes_do_socrates_24h": p.get("reclamacoes", 0), "pontos_de_erro_no_tartaro_24h": p.get("erros", 0)}


def _provas(agente: str) -> dict:
    if agente != "prometeu":
        return {}
    from . import arena_prometeu, atlas, garimpo
    nomes = [m for m in atlas._modelos_instalados_fila() if not any(k in m.lower() for k in (*garimpo.FORA, "whisper"))]
    faltam = [m for m in nomes if not arena_prometeu.tem_todas_as_provas(m)]
    return {"llms_instaladas": len(nomes), "llms_sem_as_6_provas": len(faltam)}


def medir(agente: str, agora: float | None = None) -> dict:
    agora = time.time() if agora is None else agora
    out: dict = {}
    for nome, conta in (("fila", lambda: _fila(agente, agora)), ("placar", lambda: _placar(agente)),
                        ("provas", lambda: _provas(agente))):
        try:
            out.update(conta())
        except Exception:
            log.exception("Zeus: a medida %s de %s falhou", nome, agente)
            out[nome] = None
    return out
