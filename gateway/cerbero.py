"""Cérbero — Guardião autônomo da Fila de IA, Memória (16 GB) e Processos Zumbis do Mac.

Complementa o Atlas (guardião da Esteira SDLC):
  - Atlas cuida dos cards, specs, modelos e erros de código da esteira.
  - Cérbero cuida da infraestrutura viva: fila de IA sem deadlock, RAM/Ollama saudáveis,
    reservas vencidas, kill seguro de processos e tarefas zumbis, delegação para o N2
    e métricas de controle em tempo real.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import signal
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

from . import ai_queue, atlas, audit, db, macmem, sdlc

log = logging.getLogger("gateway.cerbero")

CATEGORIA = "cerbero"
PRIORIDADE = 0  # P0: prioridade máxima quando aciona LLM
INTERVALO_PADRAO = int(os.environ.get("CERBERO_INTERVALO", "30"))
ZUMBI_FILA_S = int(os.environ.get("CERBERO_ZUMBI_FILA_S", "1800"))   # 30 min para tarefa interna sem andar
STUCK_TASK_S = int(os.environ.get("CERBERO_STUCK_TASK_S", "1200"))   # 20 min ativa sem 1 char em ao_vivo
RAM_MIN_LIVRE_GB = float(os.environ.get("CERBERO_RAM_MIN_GB", "4.5"))
RAM_CRITICA_GB = float(os.environ.get("CERBERO_RAM_CRITICA_GB", "2.2"))
SWAP_PRESSAO_GB = float(os.environ.get("CERBERO_SWAP_PRESSAO_GB", "2.0"))
SWAP_ALERTA_GB = float(os.environ.get("CERBERO_SWAP_ALERTA_GB", "4.5"))
MODELO_OCIOSO_S = int(os.environ.get("CERBERO_MODELO_OCIOSO_S", "180"))

KV_ESTADO = "cerbero_estado"
KV_PASSOS = "cerbero_passos"
KV_PAUSADO = "cerbero_pausado"
KV_DIAGNOSTICO = "cerbero_diagnostico"

# Processos que o Cérbero NUNCA pode matar em hipótese alguma
PROTEGIDOS_RE = re.compile(
    r"(gateway\.main|com\.flose\.|postgres|ollama\s+serve|whatsapp/src/main|openmetadata|"
    r"WindowServer|launchd|kernel_task|Falador/backend/server|uvicorn.*8051)",
    re.I,
)

# Padrões estritamente seguros que caracterizam processos zumbis/duplicados elegíveis a kill
ZUMBIS_SEGUROS = (
    ("worker_duplicado", re.compile(r"scripts/sdlc_autonomo\.py"), 60),
    ("pytest_worktree_preso", re.compile(r"pytest.*\.sdlc/|/\.sdlc/.*pytest"), 1200),
    ("ollama_run_orfao", re.compile(r"\bollama\s+run\b"), 1800),
    ("midia_presa", re.compile(r"\b(?:ffmpeg|yt-dlp)\b"), 2700),
)

_lock = threading.Lock()
_worker: threading.Thread | None = None


def ativo() -> bool:
    return os.environ.get("GATEWAY_CERBERO", "1") != "0"


def kill_ativo() -> bool:
    return os.environ.get("CERBERO_KILL_ATIVO", "1") != "0"


def pausado() -> bool:
    return bool(db.kv_get(KV_PAUSADO, False))


def set_pausado(valor: bool) -> dict:
    db.kv_set(KV_PAUSADO, bool(valor))
    _marcar_passo("pausado" if valor else "retomado", detalhe="Pausado manualmente" if valor else "Retomado manualmente")
    audit.record("cerbero", "pausado" if valor else "retomado", status="ok")
    return {"ok": True, "pausado": bool(valor)}


def _acao_id(tipo: str, alvo: str, bucket_min: int = 10) -> str:
    slot = int(time.time() // max(60, bucket_min * 60))
    return hashlib.sha256(f"{tipo}|{alvo}|{slot}".encode("utf-8", errors="ignore")).hexdigest()[:16]


def _app_valida_fk(app: str | None) -> str | None:
    if not app:
        return None
    row = db.one("SELECT name FROM apps WHERE name=?", (app,))
    return row["name"] if row else None


def _marcar_passo(etapa: str, alvo: str = "", detalhe: str = "") -> None:
    agora = time.time()
    est = db.kv_get(KV_ESTADO) or {}
    est.update({
        "etapa": etapa,
        "alvo_atual": alvo,
        "detalhe_atual": detalhe[:240],
        "pausado": pausado(),
        "atualizado_em": agora,
    })
    db.kv_set(KV_ESTADO, est)

    passos = db.kv_get(KV_PASSOS) or []
    passos.append({"ts": agora, "etapa": etapa, "alvo": alvo, "detalhe": detalhe[:240]})
    db.kv_set(KV_PASSOS, passos[-40:])


def _registrar_acao(
    *,
    tipo: str,
    alvo: str,
    severidade: str,
    detalhe: str,
    acao_tomada: str,
    ram_liberada_gb: float = 0.0,
    status: str = "autocura",
    app: str | None = None,
    acao_id: str | None = None,
) -> dict:
    agora = time.time()
    aid = acao_id or _acao_id(tipo, alvo)
    app_fk = _app_valida_fk(app)
    db.execute(
        "INSERT OR REPLACE INTO cerbero_acoes("
        "acao_id, tipo, app, alvo, severidade, detalhe, acao_tomada, ram_liberada_gb, status, criado_em, atualizado_em) "
        "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE((SELECT criado_em FROM cerbero_acoes WHERE acao_id=?), ?), ?)",
        (aid, tipo, app_fk, alvo[:120], severidade, detalhe[:600], acao_tomada[:600],
         round(max(0.0, float(ram_liberada_gb)), 2), status, aid, agora, agora),
    )
    audit.record("cerbero", tipo, app=app_fk, target=alvo[:120], kind=status, status="ok" if status != "erro" else "erro")
    return {"acao_id": aid, "tipo": tipo, "alvo": alvo, "status": status, "acao_tomada": acao_tomada, "ram_liberada_gb": ram_liberada_gb}


# ==================== 1. GESTÃO DA FILA DE IA ====================

def destravar_fila() -> list[dict]:
    """Destrava tarefas bloqueadas em waiting_memory quando há RAM e acorda o worker."""
    acoes: list[dict] = []
    try:
        q = ai_queue.get_queue()
    except Exception:
        return acoes

    mem = macmem.estado()
    ram_ok = mem.get("nivel", 0) < macmem.CRITICO and mem.get("livre_gb", 0) >= 4.0
    destravadas = []
    with q._cond:
        for t in q._heap:
            precisa = float(t.meta.get("precisa_gb") or 0)
            passa = precisa <= q.GRANDE_GB or q._cabe_apertado(mem, precisa, q._esperou_memoria(t))
            if getattr(t, "blocked_reason", None) == "waiting_memory" and ram_ok and passa:
                t.blocked_reason = None
                t.meta.pop("mem_retry_at", None)
                destravadas.append(t.task_id)
        if destravadas:
            q._cond.notify_all()

    if destravadas:
        msg = f"Destravou {len(destravadas)} tarefa(s) presa(s) em waiting_memory (RAM livre: {mem.get('livre_gb', 0):.1f} GB)"
        _marcar_passo("destravar_fila", destravadas[0], msg)
        acoes.append(_registrar_acao(
            tipo="destravar_fila",
            alvo=",".join(destravadas[:3]),
            severidade="alta",
            detalhe=f"Tarefas bloqueadas apesar de {mem.get('livre_gb', 0):.1f} GB livres",
            acao_tomada=msg,
            status="autocura",
        ))
    return acoes


def _tempo_dormido(ref_wall: float | None, ref_mono: float | None) -> float:
    """Tempo em que o Mac dormiu desde a referência (time.time() avança no sleep, monotonic() congela no macOS)."""
    if ref_wall is None or ref_mono is None:
        return 0.0
    return max(0.0, (time.time() - float(ref_wall)) - (time.monotonic() - float(ref_mono)))


def limpar_zumbis_fila(agora: float | None = None) -> list[dict]:
    """Remove tarefas zumbis, duplicadas internas e dessincronias entre DB e memória."""
    now = time.time() if agora is None else float(agora)
    acoes: list[dict] = []
    try:
        q = ai_queue.get_queue()
    except Exception:
        return acoes

    # C) Tarefa ativa travada (sem progresso em ao_vivo há > STUCK_TASK_S acordado) — destrava antes de julgar a fila
    with q._lock:
        ativo_t = q._active
    av = q.ao_vivo()
    if ativo_t and ativo_t.started_at:
        dormiu_at = _tempo_dormido(getattr(ativo_t, "_run_wall", None), getattr(ativo_t, "_run_mono", None)) if agora is None else 0.0
        if (now - ativo_t.started_at) - dormiu_at > STUCK_TASK_S:
            av_ts = (av or {}).get("ts")
            ultimo_ts = float(av_ts or ativo_t.started_at)
            if av_ts is not None and agora is None:
                dormiu_av = _tempo_dormido(getattr(q, "_aovivo_wall", None), getattr(q, "_aovivo_mono", None))
            else:
                dormiu_av = dormiu_at if agora is None else 0.0
            sem_prog_av = (now - ultimo_ts) - dormiu_av
            if sem_prog_av > STUCK_TASK_S:
                motivo = f"Cérbero: tarefa travada sem progresso há {int(sem_prog_av/60)} min"
                ok_cancel = q.cancel(ativo_t.task_id, by_app="cerbero", reason=motivo)
                if ok_cancel:
                    if getattr(ativo_t, "kind", "") != "transcribe":
                        try:
                            _ejetar_modelo_especifico(q, ativo_t.model)
                        except Exception:  # noqa: BLE001
                            pass
                    msg = f"Cancelou tarefa travada {ativo_t.task_id} ({ativo_t.model}, sem progresso há {int(sem_prog_av/60)} min)"
                    _marcar_passo("tarefa_travada", ativo_t.task_id, msg)
                    acoes.append(_registrar_acao(
                        tipo="tarefa_travada",
                        alvo=ativo_t.task_id,
                        severidade="critica",
                        detalhe=f"app={ativo_t.app} model={ativo_t.model}",
                        acao_tomada=msg,
                        app=ativo_t.app,
                        status="autocura",
                    ))

    # A) Deduplicar tarefas internas (atlas/sdlc/cerbero) com mesmo (category, title, model)
    #    e cancelar zumbis reais (só quando a fila não está retida, não há tarefa ativa nem avanço recente).
    duplicadas_canceladas: list[str] = []
    zumbis_antigos: list[str] = []
    with q._cond:
        held = q._held()
        ativo_agora = q._active
        worker_obj = getattr(q, "_worker", None)
        worker_vivo = bool(worker_obj is not None and worker_obj.is_alive())
        dormiu_q = _tempo_dormido(getattr(q, "_progress_wall", None), getattr(q, "_progress_mono", None)) if agora is None else 0.0
        sem_prog_q = (now - float(getattr(q, "_last_progress", now) or now)) - dormiu_q
        fila_parada = (not held) and (ativo_agora is None) and ((not worker_vivo) or sem_prog_q > ZUMBI_FILA_S)
        vistos: dict[tuple[str, str, str], ai_queue.Task] = {}
        # Percorre das mais novas para as mais velhas para manter a mais recente
        for t in sorted(q._heap, key=lambda x: x.created_at, reverse=True):
            if t.status != "queued":
                continue
            if t.category in ("atlas", "sdlc", "cerbero"):
                entrada = max(float(t.created_at), float((t.meta or {}).get("requeued_at") or 0.0))
                dormiu_t = _tempo_dormido(getattr(t, "_ref_wall", None), getattr(t, "_ref_mono", None)) if agora is None else 0.0
                if fila_parada and not getattr(t, "blocked_reason", None) and ((now - entrada) - dormiu_t) > ZUMBI_FILA_S:
                    t.status = "cancelled"
                    t.error = "Cérbero: tarefa zumbi (>30 min)"
                    t.finished_at = now
                    zumbis_antigos.append(t.task_id)
                    if not t.future.done():
                        t.future.set_exception(RuntimeError(t.error))
                    continue
                if t.title:
                    chave = (t.category, t.title, t.model)
                    if chave in vistos:
                        t.status = "cancelled"
                        t.error = "Cérbero: tarefa duplicada cancelada automaticamente"
                        t.finished_at = now
                        duplicadas_canceladas.append(t.task_id)
                        if not t.future.done():
                            t.future.set_exception(RuntimeError(t.error))
                    else:
                        vistos[chave] = t
        if duplicadas_canceladas or zumbis_antigos:
            q._heap = [t for t in q._heap if t.status == "queued"]
            import heapq
            heapq.heapify(q._heap)
            q._cond.notify_all()

    for tid in duplicadas_canceladas:
        db.execute(
            "UPDATE ai_tasks SET status='cancelled', error='Cérbero: tarefa duplicada', finished_at=? WHERE task_id=?",
            (now, tid),
        )
    for tid in zumbis_antigos:
        db.execute(
            "UPDATE ai_tasks SET status='cancelled', error='Cérbero: tarefa zumbi (>30 min)', finished_at=? WHERE task_id=?",
            (now, tid),
        )

    if duplicadas_canceladas:
        msg = f"Cancelou {len(duplicadas_canceladas)} tarefa(s) duplicada(s) na fila"
        _marcar_passo("zumbi_tarefa", duplicadas_canceladas[0], msg)
        acoes.append(_registrar_acao(
            tipo="zumbi_tarefa",
            alvo=f"duplicadas:{len(duplicadas_canceladas)}",
            severidade="media",
            detalhe=f"IDs: {', '.join(duplicadas_canceladas[:5])}",
            acao_tomada=msg,
            status="autocura",
        ))
    if zumbis_antigos:
        msg = f"Cancelou {len(zumbis_antigos)} tarefa(s) interna(s) zumbi (>30 min)"
        _marcar_passo("zumbi_tarefa", zumbis_antigos[0], msg)
        acoes.append(_registrar_acao(
            tipo="zumbi_tarefa",
            alvo=f"expiradas:{len(zumbis_antigos)}",
            severidade="media",
            detalhe=f"IDs: {', '.join(zumbis_antigos[:5])}",
            acao_tomada=msg,
            status="autocura",
        ))

    # B) Dessincronia no PostgreSQL: linhas 'running' ou 'queued' antigas que não existem mais no heap/active
    with q._lock:
        ids_memoria = {t.task_id for t in q._heap}
        ativo_id = q._active.task_id if q._active else None
        if ativo_id:
            ids_memoria.add(ativo_id)
        # pista expressa (NVIDIA, 19/12/2026): roda fora do heap, numa linha própria; não é órfã
        ids_memoria |= {tid for tid, t in q._tasks.items() if t.meta.get("expresso") and t.status in ("queued", "running")}
    linhas_db = db.query("SELECT task_id, category, status, created_at FROM ai_tasks WHERE status IN ('running', 'queued')")
    orfas_db = [
        r["task_id"] for r in linhas_db
        if r["task_id"] not in ids_memoria and (now - float(r.get("created_at") or now)) > 120
    ]
    if orfas_db:
        for tid in orfas_db:
            db.execute(
                "UPDATE ai_tasks SET status='cancelled', error='Cérbero: órfã no banco (fora da fila em memória)', finished_at=? WHERE task_id=?",
                (now, tid),
            )
        msg = f"Limpou {len(orfas_db)} tarefa(s) órfã(s) no PostgreSQL fora da memória"
        _marcar_passo("zumbi_tarefa", orfas_db[0], msg)
        acoes.append(_registrar_acao(
            tipo="zumbi_tarefa",
            alvo=f"orfas_db:{len(orfas_db)}",
            severidade="media",
            detalhe=f"IDs: {', '.join(orfas_db[:5])}",
            acao_tomada=msg,
            status="autocura",
        ))

    # D) Proteção de fluxo contra Sócrates (P5): se há tarefa de outra app esperando OU pressão crítica de RAM,
    #    Cérbero derruba tarefas do Sócrates na fila para nunca travar o fluxo (Sócrates volta sozinho no próximo ciclo!)
    with q._lock:
        outras_esperando = [t for t in q._heap if getattr(t, "category", "") != "socrates" and t.status == "queued"]
        socrates_fila = [t for t in q._heap if getattr(t, "category", "") == "socrates" and t.status == "queued"]
        socrates_ativo = q._active if (q._active and getattr(q._active, "category", "") == "socrates") else None
    pressao_s = memoria_apertada()
    if (outras_esperando or pressao_s) and (socrates_fila or (socrates_ativo and pressao_s)):
        derrubadas = 0
        for st in socrates_fila:
            q.cancel(st.task_id, by_app="cerbero")
            derrubadas += 1
        if socrates_ativo and pressao_s:
            q.cancel(socrates_ativo.task_id, by_app="cerbero")
            derrubadas += 1
        if derrubadas:
            motivo_d = "pressão de RAM/swap" if pressao_s else f"{len(outras_esperando)} tarefa(s) prioritária(s) na fila"
            msg = f"Derrubou {derrubadas} tarefa(s) P5 do 🗣️ Sócrates ({motivo_d}) — ele volta no próximo ciclo"
            _marcar_passo("derrubar_socrates", "socrates", msg)
            acoes.append(_registrar_acao(
                tipo="derrubar_socrates",
                alvo="socrates",
                severidade="baixa",
                detalhe=motivo_d,
                acao_tomada=msg,
                status="autocura",
            ))

    return acoes


# ==================== 2. GESTÃO DE MEMÓRIA & RESERVAS ====================

def liberar_reservas_expiradas(agora: float | None = None) -> list[dict]:
    """Fecha reservas de memória vencidas (`ate < now` sem `fim`) para não travar a fila."""
    now = time.time() if agora is None else float(agora)
    vencidas = db.query("SELECT id, app, model, ate FROM modelo_reservas WHERE fim IS NULL AND ate < ?", (now,))
    if not vencidas:
        return []
    for r in vencidas:
        db.execute("UPDATE modelo_reservas SET fim=? WHERE id=?", (now, r["id"]))
    msg = f"Liberou {len(vencidas)} reserva(s) de memória vencida(s)"
    _marcar_passo("reserva_expirada", vencidas[0]["id"], msg)
    return [_registrar_acao(
        tipo="reserva_expirada",
        alvo=vencidas[0]["id"],
        severidade="alta",
        detalhe=", ".join(f"{r['app']}:{r['model']}" for r in vencidas[:4]),
        acao_tomada=msg,
        app=vencidas[0].get("app"),
        status="autocura",
    )]


def top_consumidores_ram(limit: int = 8, ps_stdout: str | None = None) -> list[dict]:
    """Agrupa os maiores consumidores de RAM do Mac (para diagnóstico real de pressão nos 16 GB)."""
    if ps_stdout is None:
        try:
            r = subprocess.run(["ps", "-eo", "pid,rss,command"], capture_output=True, text=True, timeout=6)
            ps_stdout = r.stdout if r.returncode == 0 else ""
        except Exception:
            return []
    grupos: dict[str, dict] = {}
    for linha in ps_stdout.splitlines()[1:]:
        partes = linha.strip().split(None, 2)
        if len(partes) < 3:
            continue
        try:
            rss_kb = int(partes[1])
        except ValueError:
            continue
        cmd = partes[2]
        low = cmd.lower()
        if "chrome" in low:
            nome = "Google Chrome"
        elif "antigravity" in low:
            nome = "Antigravity IDE"
        elif "opencode" in low:
            nome = "OpenCode"
        elif "ollama" in low or "llama-server" in low:
            nome = "Ollama / LLM"
        elif "openjdk" in low or "openmetadata" in low or "opensearch" in low:
            nome = "OpenMetadata / Java"
        elif "postgres" in low:
            nome = "PostgreSQL"
        elif "webkit" in low or "safari" in low:
            nome = "Safari / WebKit"
        else:
            exe = os.path.basename(cmd.split()[0])
            nome = exe[:32] or "outro"
        g = grupos.setdefault(nome, {"nome": nome, "rss_mb": 0.0, "processos": 0})
        g["rss_mb"] += rss_kb / 1024.0
        g["processos"] += 1
    out = [
        {"nome": v["nome"], "ram_gb": round(v["rss_mb"] / 1024.0, 2), "ram_mb": round(v["rss_mb"]), "processos": v["processos"]}
        for v in grupos.values()
        if v["rss_mb"] >= 40
    ]
    out.sort(key=lambda x: -x["ram_mb"])
    return out[:limit]


def _cacar_ollama_runner_orfao(
    *,
    ps_stdout: str | None = None,
    matar_fn: Callable[[int, int], None] | None = None,
) -> list[dict]:
    """Encerra `ollama runner` / `llama-server` órfão (>1 GB há >2 min) quando não há tarefa nem modelo ativo."""
    if ps_stdout is None:
        try:
            r = subprocess.run(["ps", "-eo", "pid,etime,rss,command"], capture_output=True, text=True, timeout=6)
            ps_stdout = r.stdout if r.returncode == 0 else ""
        except Exception:
            return []
    rx_runner = re.compile(r"(ollama\s+runner|llama-server)", re.I)
    killer = matar_fn or os.kill
    acoes: list[dict] = []
    for linha in ps_stdout.splitlines()[1:]:
        partes = linha.strip().split(None, 3)
        if len(partes) < 4:
            continue
        try:
            pid = int(partes[0])
            idade_s = _etime_para_segundos(partes[1])
            rss_gb = int(partes[2]) / (1024 * 1024)
            cmd = partes[3]
        except ValueError:
            continue
        if PROTEGIDOS_RE.search(cmd) or not rx_runner.search(cmd):
            continue
        from . import zeus_porta
        if rss_gb >= 1.0 and idade_s >= 120 and kill_ativo() and zeus_porta.pode("cerbero", "matar processo zumbi: runner órfão do Ollama"):
            try:
                killer(pid, signal.SIGTERM)
                msg = f"Encerrou runner Ollama órfão PID {pid} ({rss_gb:.2f} GB, há {idade_s // 60} min)"
                _marcar_passo("runner_orfao", f"pid:{pid}", msg)
                acoes.append(_registrar_acao(
                    tipo="zumbi_processo",
                    alvo=f"ollama_runner:{pid}",
                    severidade="alta",
                    detalhe=f"Runner órfão sem tarefa ativa ({rss_gb:.2f} GB) · {cmd[:140]}",
                    acao_tomada=msg,
                    ram_liberada_gb=round(rss_gb, 2),
                    status="autocura",
                ))
            except Exception:
                pass
    return acoes


def memoria_apertada() -> bool:
    """A régua que derruba o Sócrates; quem pergunta antes não entra na fila para ser derrubado."""
    m = macmem.estado(max_age_s=5)
    return int(m.get("nivel") or 0) >= macmem.CRITICO or float(m.get("swap_gb") or 0) >= SWAP_ALERTA_GB


def _ejetar_modelo_especifico(q, nome: str) -> bool:
    """Descarrega um único modelo específico do Ollama (`keep_alive=0`) sem tocar no modelo ativo."""
    from . import zeus_porta
    if not zeus_porta.pode("cerbero", f"liberar RAM: ejetar {nome}"):
        return False
    try:
        if hasattr(q, "_evict"):
            q._evict(nome)
            return True
        if hasattr(q, "_http") and hasattr(q, "ollama_url"):
            q._http.post(f"{q.ollama_url}/api/generate", json={"model": nome, "keep_alive": 0}, timeout=10)
            return True
    except Exception:
        pass
    return False


def gerir_memoria_ram(
    forcar: bool = False,
    *,
    ps_stdout: str | None = None,
    matar_fn: Callable[[int, int], None] | None = None,
) -> list[dict]:
    """Gestão ativa de memória para 16 GB: anti-2-modelos → ejeção ociosa/swap → runner órfão → re-medição → só delega se continuar crítico."""
    acoes: list[dict] = []
    mem_antes = macmem.estado(max_age_s=0)
    livre_antes = float(mem_antes.get("livre_gb") or 0)
    swap_antes = float(mem_antes.get("swap_gb") or 0)
    nivel_antes = int(mem_antes.get("nivel") or 0)

    try:
        q = ai_queue.get_queue()
        with q._lock:
            ativo_t = q._active
            ultimo_prog = float(getattr(q, "_last_progress", 0.0) or 0.0)
            na_fila = list(q._heap)
        carregados = q.loaded_models()
    except Exception:
        return acoes

    # Camada A: NUNCA deixar 2+ modelos simultâneos na RAM de 16 GB
    if len(carregados) > 1:
        with q._lock:
            ativo_atual = q._active
        manter = ativo_atual.model if ativo_atual else (na_fila[0].model if na_fila else None)
        extras = [m for m in carregados if m.get("name") != manter]
        ejetados, vram_est = [], 0.0
        for m in extras:
            with q._lock:
                if q._active is not None and q._active.model == m.get("name"):
                    continue
            if _ejetar_modelo_especifico(q, m["name"]):
                ejetados.append(m["name"])
                vram_est += float(m.get("size_vram_gb") or 0)
        if ejetados:
            msg = f"Anti-2-modelos: ejetou {', '.join(ejetados)} mantendo apenas {manter or 'nenhum'}"
            _marcar_passo("liberar_ram", ",".join(ejetados), msg)
            acoes.append(_registrar_acao(
                tipo="liberar_ram",
                alvo=",".join(ejetados)[:120],
                severidade="alta",
                detalhe=f"{len(carregados)} modelos simultâneos no Ollama (livre={livre_antes:.1f} GB, swap={swap_antes:.1f} GB)",
                acao_tomada=msg,
                ram_liberada_gb=round(vram_est, 2),
                status="autocura",
            ))
            carregados = [m for m in carregados if m.get("name") not in ejetados]

    # Camada B: Ejeção preventiva quando sob pressão de RAM/swap OU ocioso há > MODELO_OCIOSO_S
    ocioso_s = (time.time() - ultimo_prog) if ultimo_prog else 0.0
    sob_pressao = forcar or nivel_antes >= macmem.AVISO or livre_antes < RAM_MIN_LIVRE_GB or swap_antes >= SWAP_PRESSAO_GB
    ocioso_demais = bool(carregados and ativo_t is None and not na_fila and ocioso_s >= MODELO_OCIOSO_S)
    with q._lock:
        ocupado_agora = q._active is not None
    if (sob_pressao or ocioso_demais) and carregados and ativo_t is None and not ocupado_agora:
        nomes = [m["name"] for m in carregados]
        vram_est = sum(float(m.get("size_vram_gb") or 0) for m in carregados)
        ejetados_n = q.evict_all(only_mine=False)
        with q._lock:
            ocupado_depois = q._active is not None
        if ejetados_n == 0 and ocupado_depois:
            nomes = []
        if nomes:
            time.sleep(0.5)
            mem_pos = macmem.estado(max_age_s=0)
            ganho = max(0.0, float(mem_pos.get("livre_gb") or 0) - livre_antes)
            ram_lib = round(ganho if ganho > 0.2 else vram_est, 2)
            motivo = "ocioso" if (ocioso_demais and not sob_pressao) else f"pressão/swap ({swap_antes:.1f} GB)"
            msg = f"Ejetou {', '.join(nomes)} ({motivo}; RAM {livre_antes:.1f} → {mem_pos.get('livre_gb', 0):.1f} GB)"
            _marcar_passo("liberar_ram", ",".join(nomes), msg)
            acoes.append(_registrar_acao(
                tipo="liberar_ram",
                alvo=",".join(nomes)[:120],
                severidade="alta" if nivel_antes >= macmem.CRITICO else "media",
                detalhe=f"Pressão={mem_antes.get('nome')}, livre={livre_antes:.1f} GB, swap={swap_antes:.1f} GB",
                acao_tomada=msg,
                ram_liberada_gb=ram_lib,
                status="autocura",
            ))
            carregados = []

    # Camada C: Se não há tarefa nem modelo carregado, caçar `ollama runner` / `llama-server` órfão segurando >=1 GB
    if ativo_t is None and not carregados and (sob_pressao or ps_stdout is not None):
        acoes.extend(_cacar_ollama_runner_orfao(ps_stdout=ps_stdout, matar_fn=matar_fn))

    # Re-medição DEPOIS da autocura: só delega para 👑 Hades (N2) se a pressão continuar crítica!
    mem_depois = macmem.estado(max_age_s=0)
    livre_dep = float(mem_depois.get("livre_gb") or 0)
    swap_dep = float(mem_depois.get("swap_gb") or 0)
    nivel_dep = int(mem_depois.get("nivel") or 0)
    ainda_critico = (swap_dep >= SWAP_ALERTA_GB) or (nivel_dep >= macmem.CRITICO) or (livre_dep < RAM_CRITICA_GB)

    if ainda_critico:
        top = top_consumidores_ram(limit=6)
        top_txt = ", ".join(f"{x['nome']} {x['ram_gb']}GB" for x in top)
        if acoes:
            tentou = "; ".join(a["acao_tomada"] for a in acoes)
        elif ativo_t is not None and carregados:
            tentou = f"modelo {ativo_t.model} em uso por tarefa ativa (não pôde ejetar)"
        else:
            tentou = "nenhum modelo carregado no Ollama para ejetar"
        d = atlas.criar_delegacao(
            alvo="cerbero:memoria",
            titulo=f"Pressão crítica de RAM/Swap no Mac ({livre_dep:.1f} GB livres · {swap_dep:.1f} GB swap)",
            acao_pedida=(
                f"Cérbero já tentou liberar RAM ({tentou}), mas a pressão continuou crítica. "
                f"Maiores consumidores agora: {top_txt or 'n/d'}. Avaliar redução de processos pesados ou limites de num_ctx."
            ),
            contexto=json.dumps({"memoria": mem_depois, "top_ram": top}, ensure_ascii=False)[:1400],
            prioridade="critica" if nivel_dep >= macmem.CRITICO else "alta",
            arquivos_sugeridos="gateway/ai_queue.py, gateway/cerbero.py, gateway/macmem.py",
            origem="cerbero",
        )
        if not d.get("duplicada"):
            acoes.append(_registrar_acao(
                tipo="liberar_ram",
                alvo="cerbero:memoria",
                severidade="critica",
                detalhe=f"Após autocura: swap={swap_dep:.1f} GB, livre={livre_dep:.1f} GB | Top: {top_txt[:220]}",
                acao_tomada=f"Pressão persistiu após autocura → Delegado para 👑 Hades ({d['delegacao_id']})",
                status="delegado",
            ))

    return acoes


# ==================== 3. KILL SEGURO DE PROCESSOS ZUMBIS ====================

def _etime_para_segundos(etime: str) -> int:
    """Converte saída `etime` do `ps` (`[[DD-]HH:]MM:SS`) em segundos."""
    s = etime.strip()
    dias = 0
    if "-" in s:
        d_str, s = s.split("-", 1)
        dias = int(d_str)
    partes = [int(p) for p in s.split(":")]
    if len(partes) == 2:
        return dias * 86400 + partes[0] * 60 + partes[1]
    if len(partes) == 3:
        return dias * 86400 + partes[0] * 3600 + partes[1] * 60 + partes[2]
    return 0


def listar_candidatos_zumbis(ps_stdout: str | None = None) -> list[dict]:
    """Identifica processos zumbis/duplicados estritamente dentro da lista branca de segurança."""
    if ps_stdout is None:
        r = subprocess.run(
            ["ps", "-eo", "pid,ppid,etime,rss,stat,command"],
            capture_output=True, text=True, timeout=10,
        )
        ps_stdout = r.stdout if r.returncode == 0 else ""

    meu_pid = os.getpid()
    candidatos: list[dict] = []
    for linha in ps_stdout.splitlines()[1:]:
        partes = linha.strip().split(None, 5)
        if len(partes) < 6:
            continue
        try:
            pid, ppid = int(partes[0]), int(partes[1])
            idade_s = _etime_para_segundos(partes[2])
            rss_kb = int(partes[3])
            stat = partes[4]
            cmd = partes[5]
        except ValueError:
            continue
        if pid == meu_pid or pid <= 1:
            continue
        if PROTEGIDOS_RE.search(cmd):
            continue

        motivo = None
        # Regra 1: Lista branca de padrões zumbis/duplicados
        for nome_regra, rx, min_idade in ZUMBIS_SEGUROS:
            if rx.search(cmd) and idade_s >= min_idade:
                motivo = f"{nome_regra} (rodando há {idade_s // 60} min)"
                break
        # Regra 2: Processo em worktree que já foi apagado do disco
        if not motivo and "/.sdlc/" in cmd and idade_s >= 300:
            m = re.search(r"(/[^\s]+/\.sdlc/[^/\s]+/[^/\s]+)", cmd)
            if m and not Path(m.group(1)).exists():
                motivo = f"worktree_removido ({m.group(1)})"

        if motivo:
            candidatos.append({
                "pid": pid,
                "ppid": ppid,
                "idade_s": idade_s,
                "ram_gb": round(rss_kb / (1024 * 1024), 3),
                "stat": stat,
                "cmd": cmd[:220],
                "motivo": motivo,
            })
    return candidatos


def cacar_processos_zumbis(
    *,
    ps_stdout: str | None = None,
    matar_fn: Callable[[int, int], None] | None = None,
) -> list[dict]:
    """Elimina processos zumbis/duplicados seguros com auditoria completa."""
    candidatos = listar_candidatos_zumbis(ps_stdout=ps_stdout)
    if not candidatos:
        return []
    acoes: list[dict] = []
    killer = matar_fn or os.kill
    for c in candidatos:
        pid = c["pid"]
        if not kill_ativo():
            acoes.append(_registrar_acao(
                tipo="zumbi_processo",
                alvo=f"pid:{pid}",
                severidade="media",
                detalhe=f"{c['motivo']} · {c['cmd']}",
                acao_tomada="Dry-run (CERBERO_KILL_ATIVO=0): kill não enviado",
                status="info",
            ))
            continue
        from . import zeus_porta
        if not zeus_porta.pode("cerbero", f"matar processo zumbi: {c['motivo']}"):
            continue
        try:
            killer(pid, signal.SIGTERM)
            msg = f"SIGTERM enviado ao PID {pid} ({c['motivo']}, ~{c['ram_gb']:.2f} GB)"
            _marcar_passo("zumbi_processo", f"pid:{pid}", msg)
            acoes.append(_registrar_acao(
                tipo="zumbi_processo",
                alvo=f"pid:{pid}",
                severidade="alta",
                detalhe=f"{c['motivo']} · {c['cmd']}",
                acao_tomada=msg,
                ram_liberada_gb=c["ram_gb"],
                status="autocura",
            ))
        except ProcessLookupError:
            pass
        except Exception as e:
            acoes.append(_registrar_acao(
                tipo="zumbi_processo",
                alvo=f"pid:{pid}",
                severidade="media",
                detalhe=c["cmd"],
                acao_tomada=f"Falha ao encerrar PID {pid}: {str(e)[:150]}",
                status="erro",
            ))
    return acoes


# ==================== 4. SAÚDE 24H, DELEGAÇÃO N2 & IA (P0) ====================

def verificar_saude_e_delegar_n2(agora: float | None = None) -> list[dict]:
    """Delega automaticamente ao N2 problemas estruturais recorrentes da fila de IA."""
    now = time.time() if agora is None else float(agora)
    desde = now - 86400
    rows = db.query(
        "SELECT status, count(*) n FROM ai_tasks WHERE created_at >= ? GROUP BY status",
        (desde,),
    )
    por_st = {r["status"]: int(r["n"]) for r in rows}
    ok = por_st.get("completed", 0)
    falhas = por_st.get("failed", 0)
    total = ok + falhas
    if total >= 10 and (falhas / total) > 0.25:
        top_err = db.query(
            "SELECT substr(COALESCE(error,'sem detalhe'), 1, 120) e, count(*) n FROM ai_tasks "
            "WHERE status='failed' AND created_at >= ? GROUP BY e ORDER BY n DESC LIMIT 3",
            (desde,),
        )
        resumo_err = "; ".join(f"{r['n']}x {r['e']}" for r in top_err)
        taxa = round(falhas / total * 100, 1)
        res = atlas.criar_delegacao(
            alvo="cerbero:fila",
            titulo=f"Taxa alta de falhas na fila de IA ({taxa}% nas últimas 24h)",
            acao_pedida=f"Investigar e eliminar causa raiz das falhas recorrentes: {resumo_err}",
            contexto=f"24h: {ok} ok, {falhas} falhas ({taxa}%)",
            prioridade="alta" if taxa < 50 else "critica",
            arquivos_sugeridos="gateway/ai_queue.py, gateway/disco.py",
            origem="cerbero",
        )
        if not res.get("duplicada"):
            return [_registrar_acao(
                tipo="delegacao_n2",
                alvo="cerbero:fila",
                severidade="alta",
                detalhe=resumo_err,
                acao_tomada=f"Delegado ao agente N2 ({res['delegacao_id']})",
                status="delegado",
            )]
    return []


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict:
    """Usa a LLM local (P0) pela fila de IA para gerar diagnóstico profundo e recomendações de infraestrutura."""
    _marcar_passo("diagnostico_ia", "fila", "Consultando LLM local (P0) para diagnóstico da fila e memória")
    mc = metricas_controle()
    mem = macmem.estado()
    ultimas_acoes = db.query(
        "SELECT tipo, alvo, severidade, detalhe, acao_tomada, status FROM cerbero_acoes ORDER BY atualizado_em DESC LIMIT 10"
    )
    prompt = (
        "Você é o Cérbero, engenheiro SRE guardião da Fila de IA e da Memória de um Mac Mini de 16 GB.\n"
        "Analise o estado abaixo e responda SOMENTE em JSON válido (pt-BR, curto e objetivo):\n"
        "{\n"
        '  "diagnostico": "2 frases sobre a saúde real da fila e RAM",\n'
        '  "acoes_imediatas": ["ação 1", "ação 2"],\n'
        '  "delegar_n2": true,\n'
        '  "tarefa_n2_titulo": "melhoria estrutural prioritária (ou vazio)",\n'
        '  "tarefa_n2_acao": "o que o engenheiro N2 deve mudar no código (ou vazio)"\n'
        "}\n\n"
        f"MEMÓRIA: {json.dumps(mem, ensure_ascii=False)}\n"
        f"MÉTRICAS CONTROLE: {json.dumps(mc, ensure_ascii=False)}\n"
        f"ÚLTIMAS AÇÕES: {json.dumps(ultimas_acoes, ensure_ascii=False)[:2000]}\n"
    )
    fn = pedir or atlas.pedir_llm
    resp = fn(prompt, "Cérbero diagnóstico de fila/RAM")
    if not resp.get("ok"):
        _marcar_passo("vigiando", "", f"Diagnóstico IA falhou: {resp.get('error', '?')}")
        return {"ok": False, "error": resp.get("error", "falha na fila")}

    dados = atlas._extrair_json(resp.get("response", ""))
    if not isinstance(dados, dict):
        dados = {"diagnostico": str(resp.get("response", ""))[:400], "acoes_imediatas": []}
    diag = {
        "quando": time.time(),
        "modelo": resp.get("model"),
        "task_id": resp.get("task_id"),
        "diagnostico": str(dados.get("diagnostico") or resp.get("response", "")[:400]),
        "acoes_imediatas": [str(x)[:200] for x in (dados.get("acoes_imediatas") or [])[:5]],
    }
    db.kv_set(KV_DIAGNOSTICO, diag)
    if dados.get("delegar_n2") and dados.get("tarefa_n2_titulo"):
        atlas.criar_delegacao(
            alvo="cerbero:infra",
            titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"],
            prioridade="alta",
            arquivos_sugeridos="gateway/ai_queue.py, gateway/cerbero.py",
            origem="cerbero",
        )
    _registrar_acao(
        tipo="diagnostico_ia",
        alvo="fila_ia",
        severidade="baixa",
        detalhe=diag["diagnostico"][:300],
        acao_tomada="Diagnóstico gerado via LLM local (P0)",
        status="info",
    )
    _marcar_passo("vigiando", "", "Diagnóstico IA concluído")
    return {"ok": True, **diag}


# ==================== 5. MÉTRICAS DA FILA DE IA (6 SLOs) & CONTROLE ====================

def _percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ord_v = sorted(valores)
    idx = min(len(ord_v) - 1, max(0, int(round((p / 100.0) * (len(ord_v) - 1)))))
    return round(float(ord_v[idx]), 1)


def metricas_fila_ia(agora: float | None = None) -> dict:
    """Calcula as 6 métricas oficiais (SLOs) da Fila de IA + throughput 24h."""
    from . import panteao
    now = time.time() if agora is None else float(agora)
    desde = now - 86400

    rows = db.query(
        "SELECT status, duration_s, created_at, started_at, error "
        "FROM ai_tasks WHERE created_at >= ?",
        (desde,),
    )
    ok_n = 0
    falha_n = 0
    timeout_n = 0
    esperas: list[float] = []
    latencias_ok: list[float] = []
    for r in rows:
        st = str(r.get("status") or "")
        if st == "completed":
            ok_n += 1
            if r.get("duration_s") is not None:
                latencias_ok.append(max(0.0, float(r["duration_s"])))
        elif st == "failed":
            falha_n += 1
            err = str(r.get("error") or "").lower()
            if "timed out" in err or "timeout" in err or "llama-server" in err:
                timeout_n += 1
        if r.get("started_at") is not None and r.get("created_at") is not None:
            w = float(r["started_at"]) - float(r["created_at"])
            if 0.0 <= w <= 86400.0:
                esperas.append(w)

    tot = ok_n + falha_n
    sucesso_pct = round(ok_n / tot * 100, 1) if tot else 100.0
    timeout_pct = round(timeout_n / tot * 100, 1) if tot else 0.0
    espera_p95 = _percentil(esperas, 95.0)
    lat_media = round(sum(latencias_ok) / len(latencias_ok), 1) if latencias_ok else 0.0
    throughput_h = round(ok_n / 24.0, 1)

    profundidade = 0
    bloqueadas = 0
    fila_retida = False
    try:
        q = ai_queue.get_queue()
        with q._lock:
            profundidade = len(q._heap)
            bloqueadas = sum(1 for t in q._heap if getattr(t, "blocked_reason", None) == "waiting_memory")
            fila_retida = bool(q._held())
    except Exception:
        pass
    if not fila_retida:
        try:
            from . import talos_calor
            fila_retida = bool(talos_calor.ativo())
        except Exception:
            pass

    mem = macmem.estado()
    livre_gb = round(float(mem.get("livre_gb") or 0), 2)
    swap_gb = round(float(mem.get("swap_gb") or 0), 2)
    nivel = int(mem.get("nivel") or 0)

    slos = [
        panteao.slo(
            "taxa_sucesso_24h", "1. Taxa de Sucesso 24h", sucesso_pct, "%", ">= 85%",
            sucesso_pct >= 85.0 or tot < 5,
            critica=(tot >= 10 and sucesso_pct < 70.0),
            detalhe=f"{ok_n} ok / {falha_n} falhas em 24h",
        ),
        panteao.slo(
            "taxa_timeout_24h", "2. Taxa de Timeout 24h", timeout_pct, "%", "<= 10%",
            timeout_pct <= 10.0 or tot < 5,
            critica=(tot >= 10 and timeout_pct > 15.0),
            detalhe=f"{timeout_n} timeouts/llama-server de {tot} tarefas",
        ),
        panteao.slo(
            "espera_p95_s", "3. Espera p95 na Fila", espera_p95, "s", "<= 180s",
            espera_p95 <= 180.0,
            critica=(espera_p95 > 360.0),
            detalhe=f"amostra de {len(esperas)} tarefas iniciadas",
        ),
        panteao.slo(
            "latencia_media_s", "4. Latência Média LLM", lat_media, "s", "<= 90s",
            lat_media <= 90.0 or not latencias_ok,
            critica=(lat_media > 150.0),
            detalhe=f"média de {len(latencias_ok)} concluídas · {throughput_h}/h",
        ),
        panteao.slo(
            "fila_profundidade", "5. Profundidade & Bloqueios", profundidade, " na fila", "<= 6 e 0 RAM",
            profundidade <= 6 and bloqueadas == 0,
            critica=(not fila_retida and (profundidade > 12 or bloqueadas >= 3)),
            detalhe=f"{profundidade} esperando · {bloqueadas} bloqueadas por RAM" + (" · fila retida/pausada" if fila_retida else ""),
        ),
        panteao.slo(
            "margem_memoria_16gb", "6. Margem RAM & Swap (16 GB)", livre_gb, " GB", ">= 4.5 GB · Swap <= 2.0",
            livre_gb >= RAM_MIN_LIVRE_GB and swap_gb <= SWAP_PRESSAO_GB and nivel < macmem.AVISO,
            critica=(livre_gb < RAM_CRITICA_GB or swap_gb >= SWAP_ALERTA_GB or nivel >= macmem.CRITICO),
            detalhe=f"livre={livre_gb:.1f} GB · swap={swap_gb:.1f} GB · pressão={mem.get('nome')}",
        ),
    ]
    av = panteao.avaliar_slos(slos)
    return {
        **av,
        "taxa_sucesso_24h_pct": sucesso_pct,
        "taxa_timeout_24h_pct": timeout_pct,
        "timeouts_24h": timeout_n,
        "espera_p95_s": espera_p95,
        "latencia_media_s": lat_media,
        "throughput_por_hora": throughput_h,
        "profundidade_fila": profundidade,
        "bloqueadas_ram": bloqueadas,
    }


_ULTIMO_PROMETEU_TS: float = 0.0
_COOLDOWN_PULL_FALHA: dict[str, float] = {}
_COOLDOWN_PULL_S: float = 1800.0  # 30 min entre retentativas automáticas após falha de SSD/pull
_INSTALANDO_LOCK = threading.Lock()
_INSTALANDO_ARMAS: set[str] = set()


def armas_em_instalacao() -> list[str]:
    with _INSTALANDO_LOCK:
        return sorted(_INSTALANDO_ARMAS)


def _registrar_cooldown_pull(mod: str) -> None:
    agora_cd = time.time()
    _COOLDOWN_PULL_FALHA[mod] = agora_cd
    try:
        cds = dict(db.kv_get("cerbero_cooldown_pull") or {})
        cds[mod] = agora_cd
        db.kv_set("cerbero_cooldown_pull", cds)
    except Exception:
        pass


def cuidar_das_metricas(agora: float | None = None, *, prometeu_fn: Callable[[], dict] | None = None) -> dict:
    """Cérbero analisa as 6 métricas da fila de IA, age em N1 para trazê-las ao verde e só delega se crítico persistir."""
    global _ULTIMO_PROMETEU_TS
    from . import panteao
    mf = metricas_fila_ia(agora=agora)
    if not mf["violados"]:
        return {"avaliacao": mf, "acoes": [], "delegacoes": [], "tentativas": {}}

    def _chamar_prometeu(_item):
        global _ULTIMO_PROMETEU_TS
        if prometeu_fn:
            r = prometeu_fn()
        else:
            now_p = time.time()
            if (now_p - _ULTIMO_PROMETEU_TS) < 600.0:
                return "Prometeu já recalibrou nos últimos 10 min (cooldown ativo)"
            _ULTIMO_PROMETEU_TS = now_p
            from . import prometeu
            r = prometeu.rodar_ciclo()
        cal = (r or {}).get("calibracao") or {}
        return f"Prometeu recalibrou modelos (titular={cal.get('novo') or 'mantido'})"

    acoes_n1 = {
        "taxa_sucesso_24h": _chamar_prometeu,
        "taxa_timeout_24h": _chamar_prometeu,
        "espera_p95_s": lambda _i: f"Destravou fila e limpou zumbis ({len(destravar_fila()) + len(limpar_zumbis_fila())} ações)",
        "fila_profundidade": lambda _i: f"Destravou fila e limpou reservas ({len(destravar_fila()) + len(liberar_reservas_expiradas())} ações)",
        "latencia_media_s": lambda _i: f"Forçou limpeza de RAM/anti-2-modelos ({len(gerir_memoria_ram(forcar=True))} ações)",
        "margem_memoria_16gb": lambda _i: f"Forçou liberação preventiva de RAM ({len(gerir_memoria_ram(forcar=True))} ações)",
    }
    return panteao.cuidar_slos(
        "cerbero",
        mf["slos"],
        acoes_n1=acoes_n1,
        reavaliar_fn=lambda: metricas_fila_ia(agora=agora)["slos"],
        arquivos_sugeridos="gateway/ai_queue.py, gateway/cerbero.py, gateway/macmem.py",
        delegar_criticos=True,
    )


def metricas_controle(agora: float | None = None) -> dict:
    """Métricas de controle completas do Cérbero: saúde da fila, autocura, delegação e solução N2."""
    now = time.time() if agora is None else float(agora)
    desde = now - 86400

    # Fila 24h
    rows_24h = db.query(
        "SELECT status, count(*) n, avg(CASE WHEN started_at IS NOT NULL THEN started_at - created_at END) wait_s "
        "FROM ai_tasks WHERE created_at >= ? GROUP BY status",
        (desde,),
    )
    por_st = {r["status"]: int(r["n"]) for r in rows_24h}
    ok_24h = por_st.get("completed", 0)
    falha_24h = por_st.get("failed", 0)
    tot_24h = ok_24h + falha_24h
    sucesso_24h_pct = round(ok_24h / tot_24h * 100, 1) if tot_24h else 100.0
    waits = [float(r["wait_s"]) for r in rows_24h if r.get("wait_s") is not None]
    espera_media_s = round(sum(waits) / len(waits), 1) if waits else 0.0

    # Ações do Cérbero
    acoes = db.query("SELECT tipo, status, ram_liberada_gb FROM cerbero_acoes")
    incidentes = [a for a in acoes if a.get("status") in ("autocura", "delegado", "erro")]
    autocuras = sum(1 for a in incidentes if a.get("status") == "autocura")
    ram_liberada_total = round(sum(float(a.get("ram_liberada_gb") or 0) for a in acoes), 2)
    zumbis_proc = sum(1 for a in acoes if a.get("tipo") == "zumbi_processo" and a.get("status") == "autocura")
    zumbis_tar = sum(1 for a in acoes if a.get("tipo") == "zumbi_tarefa" and a.get("status") == "autocura")
    destravados = sum(1 for a in acoes if a.get("tipo") in ("destravar_fila", "tarefa_travada") and a.get("status") == "autocura")

    # Delegações do Cérbero para o N2
    dels = db.query("SELECT status FROM atlas_delegacoes WHERE origem = 'cerbero'")
    n2_total = len(dels)
    n2_concluidas = sum(1 for d in dels if d.get("status") == "concluida")
    n2_pendentes = sum(1 for d in dels if d.get("status") in ("pendente", "em_andamento"))

    base_total = len(incidentes)
    autocura_pct = round(autocuras / base_total * 100, 1) if base_total else None
    delegacao_n2_pct = round(n2_total / max(base_total, n2_total) * 100, 1) if max(base_total, n2_total) else None
    solucao_n2_pct = round(n2_concluidas / n2_total * 100, 1) if n2_total else None

    # Score de saúde da fila (0-100%)
    mem = macmem.estado()
    penalidade_ram = 0 if mem.get("nivel", 0) < macmem.AVISO else (15 if mem.get("nivel") == macmem.AVISO else 35)
    if float(mem.get("swap_gb") or 0) >= SWAP_PRESSAO_GB:
        penalidade_ram += 10 if float(mem.get("swap_gb") or 0) < SWAP_ALERTA_GB else 20
    penalidade_falha = round((100.0 - sucesso_24h_pct) * 0.5, 1)
    bloqueadas = 0
    try:
        q = ai_queue.get_queue()
        with q._lock:
            bloqueadas = sum(1 for t in q._heap if getattr(t, "blocked_reason", None) == "waiting_memory")
    except Exception:
        pass
    penalidade_bloq = min(25, bloqueadas * 5)
    saude_fila_pct = round(max(0.0, min(100.0, 100.0 - penalidade_ram - penalidade_falha - penalidade_bloq)), 1)

    mf = metricas_fila_ia(agora=now)
    return {
        "saude_fila_pct": saude_fila_pct,
        "nota_slos_pct": mf["nota_slos_pct"],
        "taxa_sucesso_fila_24h_pct": sucesso_24h_pct,
        "taxa_timeout_24h_pct": mf["taxa_timeout_24h_pct"],
        "espera_media_fila_s": espera_media_s,
        "espera_p95_s": mf["espera_p95_s"],
        "latencia_media_s": mf["latencia_media_s"],
        "throughput_por_hora": mf["throughput_por_hora"],
        "tarefas_ok_24h": ok_24h,
        "tarefas_falha_24h": falha_24h,
        "bloqueadas_ram_agora": bloqueadas,
        "total_incidentes": base_total,
        "autocuras": autocuras,
        "autocura_cerbero_pct": autocura_pct,
        "delegacao_n2_pct": delegacao_n2_pct,
        "n2_total": n2_total,
        "n2_concluidas": n2_concluidas,
        "n2_pendentes": n2_pendentes,
        "solucao_n2_pct": solucao_n2_pct,
        "zumbis_processos_mortos": zumbis_proc,
        "zumbis_tarefas_limpas": zumbis_tar,
        "travamentos_destravados": destravados,
        "ram_liberada_total_gb": ram_liberada_total,
        "slos": mf["slos"],
    }


def rodar_ciclo(*, forcar_ram: bool = False) -> dict:
    """Executa uma ronda completa do Cérbero: fila → zumbis fila → reservas → RAM → zumbis SO → saúde N2."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "cérbero já está em ronda"}
    inicio = time.time()
    try:
        _marcar_passo("rondando", "fila_ia", "Inspeção de fila, RAM, reservas e processos zumbis...")
        acoes: list[dict] = []
        acoes += liberar_reservas_expiradas()
        acoes += limpar_zumbis_fila()
        acoes += destravar_fila()
        acoes += gerir_memoria_ram(forcar=forcar_ram)
        acoes += cacar_processos_zumbis()
        acoes += verificar_saude_e_delegar_n2()
        res_slos = cuidar_das_metricas()
        acoes += res_slos.get("acoes") or []

        fim = time.time()
        resumo_fim = (
            f"Ronda concluída em {round(fim - inicio, 1)}s · {len(acoes)} ação(ões) executada(s)"
            if acoes else f"Ronda limpa ({round(fim - inicio, 1)}s) · fila e memória saudáveis"
        )
        _marcar_passo("vigiando", "", resumo_fim)
        est = db.kv_get(KV_ESTADO) or {}
        est.update({"ultima_ronda": fim, "duracao_s": round(fim - inicio, 1), "acoes_ultima_ronda": len(acoes)})
        db.kv_set(KV_ESTADO, est)
        return {"ok": True, "acoes": acoes, "estado": est}
    finally:
        _lock.release()


def estado_completo() -> dict:
    """Snapshot completo em tempo real para `/v1/cerbero`, `/v1/admin/cerbero` e HTML do Gateway."""
    est = db.kv_get(KV_ESTADO) or {}
    est.setdefault("etapa", "vigiando")
    est["pausado"] = pausado()
    est["worker_ativo"] = bool(_worker is not None and _worker.is_alive())
    est["kill_ativo"] = kill_ativo()

    mem = macmem.estado()
    fila_info = {"ativa": None, "na_fila": 0, "bloqueadas_ram": 0, "pausada": False, "modelos_carregados": []}
    try:
        q = ai_queue.get_queue()
        with q._lock:
            at = q._active
            fila_info["na_fila"] = len(q._heap)
            fila_info["bloqueadas_ram"] = sum(1 for t in q._heap if getattr(t, "blocked_reason", None) == "waiting_memory")
            fila_info["pausada"] = q._held()
            if at:
                fila_info["ativa"] = {
                    "task_id": at.task_id, "app": at.app, "category": at.category,
                    "model": at.model, "priority": at.priority, "title": at.title,
                    "segundos": round(max(0.0, time.time() - (at.started_at or at.created_at)), 1),
                }
        fila_info["modelos_carregados"] = q.loaded_models()
    except Exception:
        pass

    acoes = db.query("SELECT * FROM cerbero_acoes ORDER BY atualizado_em DESC LIMIT 50")
    delegacoes = atlas.listar_delegacoes(limit=30, origem="cerbero")
    diag = db.kv_get(KV_DIAGNOSTICO) or {}

    mc = metricas_controle()
    return {
        "estado": est,
        "memoria": mem,
        "top_ram": top_consumidores_ram(limit=8),
        "fila": fila_info,
        "metricas": mc,
        "slos": mc["slos"],
        "nota_slos_pct": mc["nota_slos_pct"],
        "acoes": acoes,
        "delegacoes": delegacoes,
        "diagnostico_ia": diag,
        "passos": list(reversed((db.kv_get(KV_PASSOS) or [])[-25:])),
        "candidatos_zumbis": listar_candidatos_zumbis(),
    }


def _estimar_tamanho_gb_arma(modelo: str) -> float:
    from . import arsenal
    r = db.one("SELECT tamanho_gb FROM garimpo WHERE model = ?", (modelo,))
    if r and r.get("tamanho_gb"):
        return float(r["tamanho_gb"])
    rc = db.one("SELECT card FROM model_cards WHERE model = ?", (modelo,))
    if rc and rc.get("card"):
        try:
            sz = json.loads(rc["card"]).get("size_gb_installed")
            if sz:
                return float(sz)
        except Exception:
            pass
    return float(arsenal.descrever_arma(modelo).get("ram_tipica_gb") or 4.5)


def preparar_e_instalar_arma(
    modelo: str,
    *,
    solicitante: str = "prometeu",
    tamanho_gb: float | None = None,
    hestia_fn: Callable[..., dict] | None = None,
    pull_fn: Callable[[str], tuple[bool, str]] | None = None,
    aliviar_fn: Callable[[], int] | None = None,
    instalados_override: list[str] | None = None,
    sincrono: bool = True,
) -> dict:
    """Cadeia amarrada: Agente/🔥 Prometeu → 🐺 Cérbero → 🏺 Héstia (SSD) → 🐺 Cérbero (RAM) → Fila de IA (`pull`)."""
    from . import arsenal, hestia, panteao

    mod = (modelo or "").strip()
    arma = arsenal.descrever_arma(mod)
    cadeia: list[str] = [f"🔥 {solicitante} requisitou {arma['icone']} {arma['nome']} (`{mod}`)"]

    # 1. Já está instalada? Cérbero só garante RAM livre e libera para a Fila de IA!
    instalados = instalados_override if instalados_override is not None else atlas._modelos_instalados_fila()
    if mod in instalados:
        cadeia.append(f"🐺 Cérbero confirmou `{mod}` já instalada — pronta na Fila de IA")
        return {"ok": True, "status": "ja_instalada", "model": mod, "arma": arma, "cadeia": cadeia}

    # Arma nova é opcional. Se o SSD lota em poucos dias, não se baixa (métrica de resultado do Talos). O download que
    # uma tarefa da fila precisa para rodar não passa por aqui e continua livre.
    from . import resultado
    bloqueio = resultado.bloqueado("baixar_arma_nova")
    if bloqueio:
        cadeia.append(f"🗿 Talos segurou o download de `{mod}`: {bloqueio}")
        return {"ok": False, "status": "bloqueado_resultado", "model": mod, "arma": arma, "cadeia": cadeia, "error": bloqueio}

    em_bg = not sincrono and hestia_fn is None and pull_fn is None

    if hestia_fn is None and pull_fn is None:
        try:
            recusa = ai_queue.nao_rodam().get(mod)
        except Exception:
            recusa = None
        if recusa:
            cadeia.append(f"🐺 Cérbero bloqueou `{mod}`: marcado em nao_rodam ({recusa.get('motivo', '?')})")
            return {"ok": False, "status": "modelo_incompativel", "model": mod, "arma": arma, "cadeia": cadeia}

    # Cooldown para chamadas automáticas em background após falha recente (persistido no DB p/ sobreviver reinícios)
    if em_bg:
        ult_falha = _COOLDOWN_PULL_FALHA.get(mod, 0.0)
        if not ult_falha:
            ult_falha = float((db.kv_get("cerbero_cooldown_pull") or {}).get(mod) or 0.0)
            if ult_falha:
                _COOLDOWN_PULL_FALHA[mod] = ult_falha
        if ult_falha and (time.time() - ult_falha) < _COOLDOWN_PULL_S:
            falta_min = max(1, int((_COOLDOWN_PULL_S - (time.time() - ult_falha)) / 60))
            cadeia.append(f"🐺 Cérbero em cooldown de {falta_min} min para `{mod}` após falha recente de SSD/pull")
            return {"ok": False, "status": "cooldown_ssd", "model": mod, "arma": arma, "cadeia": cadeia}
        with _INSTALANDO_LOCK:
            if mod in _INSTALANDO_ARMAS:
                cadeia.append(f"🐺 Cérbero: `{mod}` já está em preparação/download em background")
                return {"ok": True, "status": "instalando", "model": mod, "arma": arma, "cadeia": cadeia}
            _INSTALANDO_ARMAS.add(mod)

    lancou_thread = False
    try:
        # 2. Cérbero aciona 🏺 Héstia para garantir espaço no SSD antes do download!
        tam_gb = float(tamanho_gb) if tamanho_gb is not None else _estimar_tamanho_gb_arma(mod)
        _marcar_passo("chamando_hestia", mod, f"Pedindo à 🏺 Héstia {tam_gb:.1f} GB + margem no SSD para {arma['nome']}...")
        h_fn = hestia_fn or hestia.garantir_espaco_para_arma
        res_h = h_fn(mod, tam_gb)
        cadeia.append(str(res_h.get("detalhe") or "🏺 Héstia consultada"))

        if not res_h.get("ok"):
            if em_bg:
                # SSD cheio é condição do Mac, não falha do Gateway: a chamada automática em background entra em
                # cooldown (30 min, persistido no DB) e NÃO registra erro no Tártaro.
                _registrar_cooldown_pull(mod)
                _marcar_passo("vigiando", "", f"Instalação de {mod} aguardando espaço no SSD (cooldown de {int(_COOLDOWN_PULL_S / 60)} min)")
                return {"ok": False, "status": "sem_espaco_ssd", "model": mod, "arma": arma, "hestia": res_h, "cadeia": cadeia}
            _registrar_acao(
                tipo="instalar_arma_sem_ssd", alvo=mod, severidade="alta",
                detalhe=str(res_h.get("detalhe") or "SSD insuficiente"),
                acao_tomada=f"🐺 Cérbero bloqueou download de {arma['nome']} (`{mod}`): Héstia reportou SSD insuficiente",
                status="erro",
            )
            _marcar_passo("vigiando", "", f"Instalação de {mod} aguardando espaço no SSD")
            return {"ok": False, "status": "sem_espaco_ssd", "model": mod, "arma": arma, "hestia": res_h, "cadeia": cadeia}

        if em_bg:
            try:
                mot_cd = ai_queue.get_queue()._ssd_cooldown_motivo(mod)
            except Exception:
                mot_cd = None
            if mot_cd:
                _registrar_cooldown_pull(mod)
                _marcar_passo("vigiando", "", f"Instalação de {mod} aguardando espaço no SSD (cooldown)")
                cadeia.append(f"🐺 {mot_cd}")
                return {"ok": False, "status": "sem_espaco_ssd", "model": mod, "arma": arma, "hestia": res_h, "cadeia": cadeia}

        # 3. Cérbero prepara a RAM (ejeta modelos ociosos da VRAM antes do pull/carregamento)
        ejetados = 0
        try:
            if aliviar_fn is not None:
                ejetados = int(aliviar_fn())
            else:
                ejetados = int(ai_queue.get_queue().aliviar_memoria())
        except Exception:
            ejetados = 0
        cadeia.append(f"🐺 Cérbero preparou a RAM 16 GB ({ejetados} modelo(s) ocioso(s) ejetado(s))")

        # 4. Cérbero instala o modelo na Fila de IA (`q.pull`)
        def _exec_pull() -> tuple[bool, str]:
            try:
                _marcar_passo("instalando_arma", mod, f"Baixando {arma['icone']} {arma['nome']} ({mod}) pela Fila de IA...")
                fn_p = pull_fn or ai_queue.get_queue().pull
                ok_p, why_p = fn_p(mod)
                if ok_p:
                    _COOLDOWN_PULL_FALHA.pop(mod, None)
                    try:
                        cds = dict(db.kv_get("cerbero_cooldown_pull") or {})
                        if mod in cds:
                            cds.pop(mod, None)
                            db.kv_set("cerbero_cooldown_pull", cds)
                    except Exception:
                        pass
                    db.garantir_modelo(mod)
                    atlas._MODELOS_CACHE["ts"] = 0.0
                elif pull_fn is None:
                    _registrar_cooldown_pull(mod)
                    if not sincrono and any(p in str(why_p or "").lower() for p in ("ssd", "espaço", "space", "cooldown")):
                        _marcar_passo("vigiando", "", f"Instalação de {mod} aguardando espaço no SSD (cooldown)")
                        return ok_p, str(why_p or "")
                _registrar_acao(
                    tipo="instalar_arma", alvo=mod, severidade="media" if ok_p else "alta",
                    detalhe=f"Cadeia {solicitante} → Cérbero → Héstia → Fila de IA ({tam_gb:.1f} GB)",
                    acao_tomada=(f"🐺 Cérbero instalou {arma['icone']} {arma['nome']} (`{mod}`) na Fila de IA" if ok_p else f"Falha ao instalar `{mod}`: {why_p}"),
                    status="autocura" if ok_p else "erro",
                )
                _marcar_passo("vigiando", "", f"Arma {mod} {'instalada ✅' if ok_p else 'falhou ❌'}")
                return ok_p, str(why_p or "")
            finally:
                if em_bg:
                    with _INSTALANDO_LOCK:
                        _INSTALANDO_ARMAS.discard(mod)

        if sincrono:
            ok_p, why_p = _exec_pull()
            cadeia.append(f"🐺 Fila de IA: {'instalada com sucesso ✅' if ok_p else 'falhou (' + why_p + ')'}")
            return {"ok": ok_p, "status": "instalada" if ok_p else "erro_pull", "model": mod, "arma": arma, "hestia": res_h, "error": None if ok_p else why_p, "cadeia": cadeia}

        t_bg = threading.Thread(target=_exec_pull, name=f"cerbero-pull-{mod[:24]}", daemon=True)
        lancou_thread = True
        try:
            t_bg.start()
        except Exception:
            lancou_thread = False
            raise
        cadeia.append(f"🐺 Cérbero iniciou instalação em background de `{mod}` na Fila de IA")
        return {"ok": True, "status": "instalando", "model": mod, "arma": arma, "hestia": res_h, "cadeia": cadeia}
    finally:
        if em_bg and not lancou_thread:
            with _INSTALANDO_LOCK:
                _INSTALANDO_ARMAS.discard(mod)


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    """Liga o loop contínuo do Cérbero (idempotente)."""
    global _worker
    if not ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(8)
        while True:
            try:
                if not pausado():
                    rodar_ciclo()
            except Exception as e:
                log.warning("Cérbero erro na ronda: %s", e, exc_info=True)
                audit.record("cerbero", "ronda_erro", status="erro", error=str(e)[:300])
            time.sleep(max(15, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="cerbero-agente", daemon=True)
    _worker.start()
    return _worker
