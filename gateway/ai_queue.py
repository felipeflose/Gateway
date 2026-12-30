"""Fila central de IA do Gateway (Ollama local + licenças para provedores externos).

Porta da fila do Falador (backend/ollama_queue.py), sem dependências do Falador:
- um worker, heap por (prioridade, sequência); ninguém roda Ollama em paralelo;
- teto de hardware (12 GB / lista de pesados), ajuste de num_ctx por degraus;
- pausa (opcionalmente fechando o Ollama), congelar VRAM, ejetar, cancelar, repriorizar;
- troca de modelo libera a VRAM; depois da tarefa o modelo é ejetado (keep_alive 0), como no Falador;
- "pins": modelos que uma app protege contra exclusão (ex.: júri residente do Falador);
- prompts e respostas nunca vão para a auditoria; o resultado fica em memória por 1 h para quem consulta.
"""
from __future__ import annotations

import heapq
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutTimeout
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx

from . import audit, config, db, registry
from . import macmem
from . import claude_fila, modelos_api, nvidia_api
from . import zeus

log = logging.getLogger("gateway.ai")

MAX_ALLOWED_MODEL_SIZE_GB = 12.0
MIN_FREE_DISK_GB = 15.0
NUM_CTX_STEPS = (2048, 4096, 8192, 16384)
# Caracteres por token em português, medidos no histórico da fila (01/12/2026, percentil 10: lado seguro).
# O valor antigo do gemma (4,0) fazia o Gateway achar que cabia o que não cabia, e o Ollama cortava o começo do
# pedido em silêncio (roteiros do Falador fora do assunto, 30/11).
CHARS_PER_TOKEN = 2.7
CHARS_PER_TOKEN_FAMILY = {"gemma": 3.2, "phi": 3.0, "deepseek": 2.0}
TETO_GRANDE_MAX = 8192      # modelo grande (>= 8 GB) não passa disso na GPU de 16 GB
DEFAULT_NUM_PREDICT = 1800
EXPECTED_OUTPUT = 512
HEAVY_HINTS = ("70b", "72b", "65b", "34b", "32b", "30b", "27b", "22b", "20b", "13b", "8x7b", "8x22b")
DISALLOWED_HEAVY_MODELS = {
    "dolphin-mixtral", "dolphin-mixtral:latest", "devstral-small-2", "devstral-small-2:latest", "devstral-2",
    "devstral-2:latest", "glm-4.7-flash", "glm-4.7-flash:latest", "granite4.1:30b", "granite4.1",
    "qwen2.5-coder:32b", "qwen2.5:32b", "qwen2.5:72b", "llama3.1:70b", "llama3.3:70b", "llama3.3",
    "deepseek-r1:32b", "deepseek-r1:70b", "deepseek-v3", "deepseek-v3:latest", "command-r-plus",
    "command-r-plus:latest", "mixtral:8x22b", "mixtral:8x7b", "athene-v2", "dbrx",
}
PROTECTED_CORE_MODELS = {"phi4:14b", "qwen2.5-coder:14b"}  # só para a RAM; no SSD não há mais modelo base (22/12/2026): ver disco.motivo_para_ficar
RESULT_TTL_S = 3600

# Memória: LRU de modelos ociosos e bloqueio de tarefas
MODELO_OCIOSO_MIN = 300  # 5 min sem uso para ser elegível a ejeção
MAX_WAIT_S = int(os.environ.get("AI_QUEUE_MAX_WAIT_S", "1800"))  # 30 min timeout esperando memória

_ctx_max_cache: dict[str, int] = {}


TOKENS_POR_IMAGEM = 1600


def _chars_per_token(model: str) -> float:
    m = (model or "").lower()
    return next((r for fam, r in CHARS_PER_TOKEN_FAMILY.items() if m.startswith(fam)), CHARS_PER_TOKEN)


def _contar_imagens(payload: Optional[dict]) -> int:
    if not isinstance(payload, dict):
        return 0
    n = len(payload.get("images") or ())
    for m in payload.get("messages") or ():
        if isinstance(m, dict) and m.get("images"):
            n += len(m["images"])
    return n


def tokens_precisos(chars: int, num_predict: Optional[int], model: str = "", imagens: int = 0) -> int:
    """Tokens que o pedido precisa: texto (estimado) + imagens + resposta + folga."""
    out = int(num_predict) if num_predict else EXPECTED_OUTPUT
    return int((chars or 0) / _chars_per_token(model)) + int(imagens or 0) * TOKENS_POR_IMAGEM + out + 256


def fit_num_ctx(prompt: str, num_ctx: int, num_predict: Optional[int], model: str = "",
                ctx_max: Optional[int] = None, imagens: int = 0) -> int:
    """Menor degrau >= pedido onde cabem prompt + imagens + resposta + folga. Nunca diminui o pedido."""
    need = tokens_precisos(len(prompt or ""), num_predict, model, imagens=imagens)
    if need <= num_ctx:
        return num_ctx
    chosen = next((s for s in NUM_CTX_STEPS if s >= need and s >= num_ctx), max(num_ctx, NUM_CTX_STEPS[-1]))
    if ctx_max:
        chosen = max(num_ctx, min(chosen, int(ctx_max)))
    return chosen


def is_heavy(model: str) -> bool:
    m = (model or "").lower()
    return m in DISALLOWED_HEAVY_MODELS or any(h in m for h in HEAVY_HINTS)


# Ações com "personalidade": o que a LLM foi chamada para fazer. A app pode mandar `acao`; se não mandar,
# vale o mapa do manifesto (ai.acoes: {categoria ou trecho do título: acao}); por fim, as regras abaixo.
ACOES = ("julgar", "escrever", "vetorizar", "diagnosticar", "narrar", "resumir", "fazer_prova", "jogar", "dirigir",
         "conversar", "traduzir", "classificar", "analisar", "pensar", "programar")
_REGRAS_ACAO = (
    ("programar", ("sdlc", "código", "codigo", "code", "programa", "refator", "implement", "bug", "teste unit", "patch")),
    ("jogar", ("jogar", "game", "jogo")),
    ("diagnosticar", ("diagnóstico", "diagnostico", "auditor", "sentinela", "gap")),
    ("fazer_prova", ("vestibular", "prova", "exame", "exam")),
    ("julgar", ("júri", "juri", "juiz", "jurado", "julg", "parecer", "veredito", "avalia", "copa_juizes", "plenário")),
    ("narrar", ("fala", "voz", "narra", "locução", "tts")),
    ("dirigir", ("diretor", "direção", "animação", "animacao", "cena", "storyboard")),
    ("escrever", ("roteiro", "roteirista", "redator", "redig", "escrev", "script", "texto", "post")),
    ("resumir", ("resum", "explicar", "explica", "síntese", "sintese", "tl;dr")),
    ("traduzir", ("tradu", "translat")),
    ("classificar", ("classific", "categoriz", "triagem", "rotul")),
    ("analisar", ("analis", "investig", "vídeo", "video", "inspec")),
    ("conversar", ("chat", "conversa", "palco", "pergunta", "resposta")),
)


def inferir_acao(kind: str, category: str, title: str, mapa: Optional[dict] = None, explicita: Optional[str] = None,
                 model: str = "") -> str:
    if explicita and explicita in ACOES:
        return explicita
    if kind == "embed":
        return "vetorizar"
    alvo = f"{category or ''} {title or ''}".lower()
    for chave, acao in (mapa or {}).items():
        if acao in ACOES and (chave.lower() == (category or "").lower() or chave.lower() in alvo):
            return acao
    if "vetor" in alvo or "embedding" in alvo:
        return "vetorizar"
    for acao, chaves in _REGRAS_ACAO:
        if any(c in alvo for c in chaves):
            return acao
    if "coder" in (model or "").lower() or "code" in (model or "").lower().split(":")[0]:
        return "programar"                       # modelo de código e nenhuma outra pista: está programando
    return "conversar" if kind == "chat" else "pensar"


class QueueDenied(PermissionError):
    pass


class Interrompida(Exception):
    """A tarefa de fundo cedeu a vez para um pedido urgente e volta para a fila (não é erro para quem chamou)."""


class PedidoGrandeDemais(QueueDenied):
    """O texto não cabe no contexto do modelo: o Ollama cortaria o começo em silêncio. Melhor recusar claro."""


class MemoriaInsuficienteTotal(Exception):
    """Soma das reservas ativas + modelo pedido > RAM total do Mac. Devolve 429 com retry_after."""
    def __init__(self, reservas_gb: float, precisa_gb: float, total_gb: float):
        self.reservas_gb = reservas_gb
        self.precisa_gb = precisa_gb
        self.total_gb = total_gb
        super().__init__(
            f"memória total insuficiente: reservas {reservas_gb:.1f} GB + modelo {precisa_gb:.1f} GB = "
            f"{reservas_gb + precisa_gb:.1f} GB > total {total_gb:.1f} GB"
        )


@dataclass(order=True)
class Task:
    priority: int
    seq: int
    task_id: str = field(compare=False)
    app: str = field(compare=False)
    category: str = field(compare=False)
    title: str = field(compare=False)
    model: str = field(compare=False)
    kind: str = field(compare=False)                 # generate | chat | embed | transcribe
    payload: dict = field(compare=False, default_factory=dict)
    auto_lifecycle: bool = field(compare=False, default=False)
    created_at: float = field(compare=False, default_factory=time.time)
    status: str = field(compare=False, default="queued")
    started_at: Optional[float] = field(compare=False, default=None)
    finished_at: Optional[float] = field(compare=False, default=None)
    error: Optional[str] = field(compare=False, default=None)
    result: Any = field(compare=False, default=None)
    meta: dict = field(compare=False, default_factory=dict)
    future: Future = field(compare=False, default_factory=Future)
    queued_while_held: bool = field(compare=False, default=False)
    blocked_reason: Optional[str] = field(compare=False, default=None)
    mem_wait_start: Optional[float] = field(compare=False, default=None)
    _ref_wall: float = field(compare=False, default_factory=time.time)
    _ref_mono: float = field(compare=False, default_factory=time.monotonic)
    _run_wall: Optional[float] = field(compare=False, default=None)
    _run_mono: Optional[float] = field(compare=False, default=None)

    def public(self) -> dict:
        return {
            "task_id": self.task_id, "app": self.app, "category": self.category, "title": self.title,
            "model": self.model, "kind": self.kind, "priority": self.priority, "status": self.status,
            "created_at": self.created_at, "started_at": self.started_at, "finished_at": self.finished_at,
            "duration_s": round((self.finished_at or time.time()) - self.started_at, 2) if self.started_at else 0,
            "error": self.error, "queued_while_held": self.queued_while_held,
            "has_result": self.result is not None, **{k: v for k, v in self.meta.items() if k in (
                "eval_count", "prompt_eval_count", "lifecycle_action", "num_ctx", "caller", "acao", "zeus")},
        }



# Modelos que não rodam neste Mac (pedido do Felipe, 28/11/2026: "só pode pedir os que pode rodar").
# Um download que falha por motivo que não muda sozinho marca o modelo:
#  - "requires a newer version of Ollama" → vale enquanto o Ollama for a mesma versão (atualizou, tenta de novo);
#  - não existe no registro → vale 7 dias.
# Fica no banco (sobrevive a reinício) e a fila recusa o pedido desses modelos na entrada, antes de enfileirar e
# antes da faxina do SSD. As apps consultam em GET /v1/ai/nao-rodam para nem escolher esses modelos.
# Origem: bonsai-2:2b, 46 downloads falhos numa semana (412), cada um chamando a faxina do SSD antes.
# Falha de rede não marca: essa pode passar.
KV_NAO_RODAM = "modelos_nao_rodam"
NAO_EXISTE_S = 7 * 86400
_RECUSA_VERSAO = ("requires a newer version",)
# Só palavras e códigos soltos: em 01/12/2026 um "404" dentro da assinatura de um link (erro de rede) marcou o
# qwen2.5vl:7b, que roda. Erro de rede (timeout, max retries, conexão) nunca marca.
_RECUSA_FIXA_RE = re.compile(r"requires a newer version|file does not exist|not found|\b(?:412|404)\b")
_REDE = ("max retries exceeded", "timeout", "timed out", "connection", "tls handshake", "no such host", "eof")
_versao_cache: dict = {}


def _ollama_versao(http, url: str) -> str:
    if time.time() - _versao_cache.get("ts", 0) < 300:
        return _versao_cache.get("v", "")
    try:
        v = http.get(f"{url}/api/version", timeout=3).json().get("version", "")
    except Exception:  # noqa: BLE001
        v = _versao_cache.get("v", "")
    _versao_cache.update(ts=time.time(), v=v)
    return v


def _lembrar_recusa(model: str, erro: str, versao: str = "") -> None:
    e = str(erro or "")
    if any(p in e.lower() for p in _REDE) or not _RECUSA_FIXA_RE.search(e.lower()):
        return
    d = db.kv_get(KV_NAO_RODAM, {}) or {}
    d[model] = {"motivo": " ".join(e.split())[:200], "ts": time.time(), "ollama": versao,
                "precisa_ollama_novo": any(p in e.lower() for p in _RECUSA_VERSAO)}
    db.kv_set(KV_NAO_RODAM, d)
    audit.record("ai", "model_cannot_run", target=model, status="denied", error=d[model]["motivo"])


def nao_rodam(versao_atual: str = "") -> dict[str, dict]:
    """Modelos que não rodam aqui agora, com o motivo. Remove os vencidos."""
    d = db.kv_get(KV_NAO_RODAM, {}) or {}
    vivos = {}
    for m, x in d.items():
        if x.get("precisa_ollama_novo"):
            if not versao_atual or x.get("ollama") in ("", versao_atual):
                vivos[m] = x
        elif time.time() - float(x.get("ts", 0)) < NAO_EXISTE_S:
            vivos[m] = x
    if len(vivos) != len(d):
        db.kv_set(KV_NAO_RODAM, vivos)
    return vivos

class FilaDeOutroDono(RuntimeError):
    """Outro processo (o Gateway) já é dono da fila de IA."""


_trava_fd: Optional[int] = None


def _caminho_trava() -> str:
    return config.env("GATEWAY_FILA_TRAVA", str(config.DATA_DIR / "fila_ia.lock"))


def _garantir_dono(espera_s: float = 30.0) -> None:
    """Só existe uma fila de IA (Felipe, 18/12/2026). Quem abre a fila trava um arquivo; outro processo (um script
    avulso que chame o Prometeu ou o Cérbero) não consegue a trava e para aqui, antes de mexer em tarefa nenhuma
    (o _retomar_do_banco de uma segunda cópia cancelava as tarefas da fila de verdade). No mesmo processo a trava
    vale para sempre. A espera cobre o reinício: o Gateway velho ainda saindo quando o novo sobe."""
    global _trava_fd
    if _trava_fd is not None:
        return
    import fcntl
    fd = os.open(_caminho_trava(), os.O_CREAT | os.O_RDWR, 0o600)
    fim = time.time() + espera_s
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if time.time() >= fim:
                dono = os.pread(fd, 32, 0).decode(errors="ignore").strip() or "?"
                os.close(fd)
                raise FilaDeOutroDono(f"a fila de IA já tem dono (processo {dono}); leia o estado pelo HTTP do "
                                      "Gateway ou pelo banco, sem abrir outra fila")
            time.sleep(0.5)
    os.ftruncate(fd, 0)
    os.pwrite(fd, f"{os.getpid()}\n".encode(), 0)
    _trava_fd = fd


class AIQueue:
    SSD_COOLDOWN_S = 600.0

    def __init__(self, ollama_url: Optional[str] = None, start_worker: bool = True):
        self.ollama_url = config.OLLAMA_URL if ollama_url is None else ollama_url
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._heap: list[Task] = []
        self._tasks: dict[str, Task] = {}
        self._seq = 0
        self._active: Optional[Task] = None
        self._active_resp: Any = None
        calor = False
        try:
            from . import talos_calor
            calor = bool(talos_calor.ativo())
        except Exception:
            calor = False
        self._paused = calor
        self._frozen = False
        self._reservas: dict[str, dict] = {}   # trabalho pesado fora da fila (render, lip-sync): id -> {app, gb, label, ate}
        self._reservas_pendentes = 0
        self._grandes_esperam_ate = 0.0     # depois do freio de teto (swap >= 7,5 GB): modelo grande espera o swap baixar
        self._grandes: set[str] = set()
        self._respiro_ate = 0.0   # depois de uma reserva acabar, a memória do trabalho pesado ainda está voltando
        self._ollama_closed = calor
        self._last_model: Optional[str] = None
        self._marcar_progresso()
        self._aovivo_wall: Optional[float] = None
        self._aovivo_mono: Optional[float] = None
        self._http = httpx.Client(timeout=httpx.Timeout(360.0, connect=5.0))
        self.category_priorities: dict[str, int] = db.kv_get("ai_category_priorities", {}) or {}
        self.evict_after_task: bool = bool(db.kv_get("ai_evict_after_task", True))
        # Enquanto outra fila (a antiga do Falador) também usa o Ollama, o gateway só ejeta o que ele carregou.
        # Depois da virada (gateway dono exclusivo), troca de modelo libera tudo, como a fila do Falador fazia.
        self.exclusive_ollama: bool = bool(db.kv_get("ai_exclusive_ollama", False))
        self._mine: set[str] = set()
        self._ssd_pull_lock = threading.Lock()
        self._ssd_pull_fail: dict[str, tuple[float, float]] = {}
        self._ssd_pull_fail_alvo: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._aovivo: Optional[dict] = None   # fim do texto da tarefa ativa (só memória, para o painel)
        self._worker = None
        _garantir_dono()
        self._retomar_do_banco()
        if start_worker:
            self._start_worker()

    # ---------- infraestrutura ----------
    def _retomar_do_banco(self) -> int:
        """A fila mora no banco (02/12/2026, Felipe: "a fila não para"; "qualquer coisa tem que ser registrada no
        banco"). Ao ligar, o que estava na fila ou rodando quando o Gateway caiu volta para a fila, na mesma ordem
        (prioridade, chegada); o que rodava roda de novo. Quem pediu reconsulta por GET /v1/ai/tasks/{id}.
        Tarefa antiga sem o pedido gravado (de antes desta mudança) não tem como voltar: fecha como falha."""
        rows = db.query("SELECT t.task_id, t.app, t.category, t.title, t.model, t.kind, t.priority, t.created_at, "
                        "io.payload, io.meta, io.auto_lifecycle FROM ai_tasks t "
                        "LEFT JOIN ai_task_io io ON io.task_id = t.task_id "
                        "WHERE t.status IN ('queued', 'running') ORDER BY t.created_at")
        voltaram, perdidas, descartadas_internas = 0, [], []
        for r in rows:
            if (r.get("category") or "") in ("atlas", "sdlc", "cerbero", "odisseu", "hestia", "egide", "hermes", "prometeu", "prometeu_arena", "ficha_tecnica", "prova_codigo", "argos", "mnemosine", "nemesis", "arquimedes", "demeter", "socrates", "caronte", "olimpo", "semideus", "hercules", "iolau", "asclepio"):
                descartadas_internas.append(r["task_id"])
                continue
            if not r.get("payload"):
                perdidas.append(r["task_id"])
                continue
            self._seq += 1
            meta = json.loads(r.get("meta") or "{}")
            meta["retomada"] = True
            t = Task(priority=int(r["priority"] or 4), seq=self._seq, task_id=r["task_id"], app=r["app"],
                     category=r["category"] or "", title=r["title"] or "", model=r["model"], kind=r["kind"],
                     payload=json.loads(r["payload"]), auto_lifecycle=bool(r.get("auto_lifecycle")),
                     created_at=float(r["created_at"] or time.time()), meta=meta)
            heapq.heappush(self._heap, t)
            self._tasks[t.task_id] = t
            voltaram += 1
        if voltaram:
            db.execute("UPDATE ai_tasks SET status='queued', started_at=NULL WHERE status='running'")
            log.warning("fila: %d tarefa(s) voltaram do banco depois do reinício", voltaram)
            audit.record("ai", "fila_retomada", direction="admin", kind=f"{voltaram} tarefas")
        for tid in descartadas_internas:
            db.execute("UPDATE ai_tasks SET status='cancelled', error='Gateway reiniciado: tarefa interna órfã limpa', "
                       "finished_at=? WHERE task_id=?", (time.time(), tid))
        for tid in perdidas:
            db.execute("UPDATE ai_tasks SET status='failed', error='Gateway reiniciado: tarefa sem pedido gravado', "
                       "finished_at=? WHERE task_id=?", (time.time(), tid))
        return voltaram

    def carregar(self, task_id: str) -> Optional[Task]:
        """A tarefa como está no banco (para quem reconsulta depois que ela saiu da memória ou o Gateway reiniciou)."""
        r = db.one("SELECT t.*, io.payload, io.meta, io.result FROM ai_tasks t "
                   "LEFT JOIN ai_task_io io ON io.task_id = t.task_id WHERE t.task_id=?", (task_id,))
        if not r:
            return None
        meta = json.loads(r.get("meta") or "{}")
        meta.update({k: r[k] for k in ("eval_count", "prompt_eval_count") if r.get(k) is not None})
        return Task(priority=int(r["priority"] or 4), seq=0, task_id=r["task_id"], app=r["app"],
                    category=r["category"] or "", title=r["title"] or "", model=r["model"], kind=r["kind"],
                    payload=json.loads(r["payload"]) if r.get("payload") else {},
                    created_at=float(r["created_at"] or 0), status=r["status"], started_at=r.get("started_at"),
                    finished_at=r.get("finished_at"), error=r.get("error"),
                    result=json.loads(r["result"]) if r.get("result") else None, meta=meta)
    def _marcar_progresso(self) -> None:
        agora = time.time()
        self._last_progress = agora
        self._progress_wall = agora
        self._progress_mono = time.monotonic()

    def _start_worker(self):
        self._worker = threading.Thread(target=self._loop, daemon=True, name="gateway-ai-worker")
        self._worker.start()

    def _ensure_worker(self):
        if self._worker is not None and not self._worker.is_alive():
            log.warning("worker da fila morto; reiniciando")
            self._start_worker()

    def _held(self) -> bool:
        return self._paused or self._frozen or self._reservas_pendentes > 0

    # ---------- reservas de memória (trabalho pesado fora da fila) ----------
    RESERVA_ESPERA_S = 900
    RESPIRO_S = 45

    def _reservas_ativas(self) -> list[dict]:
        agora = time.time()
        with self._lock:
            for k in [k for k, r in self._reservas.items() if r["ate"] < agora]:
                audit.record("ai", "mem_lease_expired", app=self._reservas[k]["app"], ref=k)
                del self._reservas[k]
            return [dict(r, id=k) for k, r in self._reservas.items()]

    def reservar_memoria(self, app: str, gb: float, label: str = "", ttl_s: float = 1800) -> dict:
        """A app vai rodar algo pesado fora da fila (ex.: lip-sync em torch/MPS de 11 GB). A fila termina a tarefa
        atual, não começa outra, tira os modelos da RAM e só volta a carregar modelo que cabe de verdade até a
        reserva acabar. Foi a falta disto que travou o Mac em 26/11/2026 (Wav2Lip 11 GB + phi4 9 GB)."""
        import uuid
        with self._cond:
            self._reservas_pendentes += 1
        try:
            fim = time.time() + self.RESERVA_ESPERA_S
            while time.time() < fim:
                with self._lock:
                    if self._active is None:
                        break
                time.sleep(1)
            with self._lock:
                ocupado = self._active is not None
            if ocupado:
                audit.record("ai", "mem_lease_timeout", app=app, kind=label[:80], status="error")
                return {"ok": False, "erro": "a fila não terminou a tarefa atual a tempo", "livre_gb": macmem.estado()["livre_gb"]}
            n = self.evict_all(only_mine=False)
            rid = uuid.uuid4().hex[:12]
            with self._lock:
                self._reservas[rid] = {"app": app, "gb": float(gb), "label": label[:120],
                                       "ate": time.time() + max(60.0, min(float(ttl_s), 7200.0)), "desde": time.time()}
            audit.record("ai", "mem_lease", app=app, ref=rid, kind=label[:80], error=f"{gb} GB; ejetados {n}")
            return {"ok": True, "id": rid, "livre_gb": macmem.estado(max_age_s=0)["livre_gb"], "ejetados": n}
        finally:
            with self._cond:
                self._reservas_pendentes -= 1
                self._cond.notify_all()

    def liberar_memoria(self, rid: str) -> bool:
        with self._cond:
            r = self._reservas.pop(rid, None)
            if r:
                self._marcar_progresso()
            self._cond.notify_all()
        if r:
            self._respiro_ate = time.time() + self.RESPIRO_S
            audit.record("ai", "mem_lease_end", app=r["app"], ref=rid, kind=r["label"][:80],
                         latency_ms=int((time.time() - r["desde"]) * 1000))
        return r is not None

    def ollama_up(self) -> bool:
        try:
            return self._http.get(f"{self.ollama_url}/api/tags", timeout=2).status_code == 200
        except Exception:
            return False

    def installed_models(self) -> list[dict]:
        try:
            r = self._http.get(f"{self.ollama_url}/api/tags", timeout=3)
            return [{"name": m.get("name"), "size_gb": round((m.get("size") or 0) / 1024 ** 3, 2),
                     "modified_at": m.get("modified_at")} for m in r.json().get("models", [])]
        except Exception:
            return []

    def loaded_models(self) -> list[dict]:
        try:
            r = self._http.get(f"{self.ollama_url}/api/ps", timeout=3)
            return [{"name": m.get("name"), "size_vram_gb": round((m.get("size_vram") or 0) / 1024 ** 3, 2),
                     "expires_at": m.get("expires_at")} for m in r.json().get("models", [])]
        except Exception:
            return []

    def model_context_max(self, model: str) -> Optional[int]:
        if model in _ctx_max_cache:
            return _ctx_max_cache[model] or None
        val = 0
        try:
            info = self._http.post(f"{self.ollama_url}/api/show", json={"model": model}, timeout=5).json().get(
                "model_info") or {}
            vals = [int(v) for k, v in info.items() if k.endswith(".context_length") and isinstance(v, (int, float))]
            val = min(vals) if vals else 0
        except Exception:
            val = 0
        _ctx_max_cache[model] = val
        return val or None

    # ---------- permissões ----------
    def _check(self, app: dict, model: str, provider: str = "ollama") -> None:
        if app.get("admin"):
            return
        ai = app["manifest"].get("ai", {})
        providers = ai.get("providers") or []
        if provider not in providers:
            raise QueueDenied(f"app '{app['name']}' não declarou o provedor '{provider}' em ai.providers")
        models = ai.get("models") or []
        base = model.split(":")[0]
        if "*" not in models and model not in models and base not in models and f"{base}:latest" not in models:
            raise QueueDenied(f"modelo '{model}' não está em ai.models da app '{app['name']}'")
        if not registry.rate_ok(f"ai:{app['name']}", int(ai.get("max_calls_per_min", 30))):
            raise QueueDenied(f"limite de {ai.get('max_calls_per_min')} chamadas/min da app '{app['name']}'")

    def _priority_for(self, app: dict, category: str, requested: Optional[int]) -> int:
        ai = app["manifest"].get("ai", {}) if not app.get("admin") else {}
        floor = int(ai.get("priority", 0 if app.get("admin") else 4))
        cats = ai.get("categories") or {}
        if category in cats:
            base = int(cats[category])
        elif category in self.category_priorities:
            base = int(self.category_priorities[category])
        else:
            base = floor
        # A app pode pedir prioridade, mas nunca acima (número menor) do piso declarado no manifesto
        if requested is not None:
            base = int(requested)
        if not app.get("admin"):
            allowed_min = min([floor, *[int(v) for v in cats.values()]]) if cats else floor
            base = max(base, allowed_min)
        return max(0, min(5, base))

    # ---------- pista expressa: NVIDIA (Felipe, 19/12/2026) ----------
    # "Quando o Hércules e o Asclépio forem chamados, eles precisam passar pela fila; passam na frente de todo mundo e
    # passam direto; precisamos saber de tudo: log, Tártaro, auditoria, lastro completo."
    # A tarefa é gravada como as outras (ai_tasks, ai_task_io, auditoria; falha vai ao Tártaro), com prioridade 0, mas
    # não entra no heap: roda já, numa linha própria, porque não usa memória nem modelo do Mac e não pode esperar
    # a vez de um modelo local. Só quem está em forja_nvidia.PELA_FILA pode pedir.
    def _submit_expresso(self, app: dict, *, kind: str, model: str, payload: dict, title: str,
                         caller: Optional[str]) -> Task:
        from . import forja_nvidia
        if kind not in ("generate", "chat"):
            raise QueueDenied(f"modelo '{model}' é da NVIDIA: só texto (generate/chat)")
        if modelos_api.eh_api(model):                      # pago: só a esteira, com o token admin, até o teto do dia
            ok, porque = modelos_api.pode_usar()
            if caller != "sdlc" or not app.get("admin") or not ok:
                audit.record("ai", "denied_api", app=app["name"], target=model, status="denied", error=f"caller={caller}; {porque}")
                raise QueueDenied(f"modelo '{model}' é pago: só a esteira usa; {porque}")
        elif claude_fila.eh_claude(model):
            if caller not in claude_fila.QUEM:
                audit.record("ai", "denied_claude", app=app["name"], target=model, status="denied", error=f"caller={caller}")
                raise QueueDenied(f"modelo '{model}' é da assinatura do Claude: na fila, só {', '.join(claude_fila.QUEM)} usa")
        elif caller not in forja_nvidia.PELA_FILA:
            audit.record("ai", "denied_nvidia", app=app["name"], target=model, status="denied", error=f"caller={caller}")
            raise QueueDenied(f"modelo '{model}' é da NVIDIA: por enquanto só o Hércules e o Asclépio usam, e o Zeus de reserva "
                              f"(e o Prometeu, para provar); quem pediu: {caller or 'ninguém'}")
        category = str(caller)
        text = payload.get("prompt") or "".join(str(m.get("content") or "") for m in payload.get("messages") or [])
        meta: dict = {"caller": caller, "acao": "nuvem", "expresso": True, "prompt_chars": len(text)}
        t = Task(priority=0, seq=0, task_id=f"ai_{uuid.uuid4().hex[:12]}", app=app["name"], category=category,
                 title=(title or "")[:160], model=model, kind=kind, payload=payload, meta=meta)
        db.garantir_modelo(model)
        db.execute("INSERT INTO ai_tasks(task_id,app,category,title,model,kind,priority,status,created_at,prompt_chars)"
                   " VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (t.task_id, t.app, category, t.title, model, kind, 0, "queued", t.created_at, len(text)))
        db.execute("INSERT INTO ai_task_io(task_id,payload,meta,auto_lifecycle,gravado_em) VALUES(?,?,?,?,?)",
                   (t.task_id, json.dumps(payload, ensure_ascii=False, default=str),
                    json.dumps(meta, ensure_ascii=False, default=str), 0, time.time()))
        # dois pedidos juntos passam os dois pelo teto acima: reconfere já com a linha gravada, e na dúvida não paga
        if modelos_api.eh_api(model) and modelos_api.usadas_hoje() > modelos_api.MAX_DIA:
            db.execute("DELETE FROM ai_task_io WHERE task_id=?", (t.task_id,))
            db.execute("DELETE FROM ai_tasks WHERE task_id=?", (t.task_id,))
            raise QueueDenied(f"modelo '{model}': teto de {modelos_api.MAX_DIA} chamadas pagas por dia")
        with self._lock:
            self._tasks[t.task_id] = t
        audit.record("ai", "queued", app=app["name"], target=model, ref=t.task_id, kind=f"{category}:nuvem_expressa")
        threading.Thread(target=self._rodar_expresso, args=(t,), name=f"fila-expressa-{t.task_id}", daemon=True).start()
        return t

    def _rodar_expresso(self, t: Task) -> None:
        exc: Optional[BaseException] = None
        t.status, t.started_at = "running", time.time()
        db.execute("UPDATE ai_tasks SET status='running', started_at=? WHERE task_id=?", (t.started_at, t.task_id))
        try:
            t.result = self._execute(t, t.model)
            t.status = "completed"
        except Exception as e:  # noqa: BLE001
            t.status, t.error, exc = "failed", str(e)[:500], e
        t.meta["lifecycle_action"] = "nuvem: pista expressa, nada a ejetar"
        self._registrar_fim(t, t.model, exc)
        self._gc()

    # ---------- enfileirar ----------
    def submit(self, app: dict, *, kind: str, model: str, payload: dict, category: Optional[str] = None,
               title: str = "", priority: Optional[int] = None, auto_lifecycle: bool = False,
               caller: Optional[str] = None, acao: Optional[str] = None) -> Task:
        model = (model or "").split(" ")[0].strip()
        if not model:
            raise QueueDenied("modelo obrigatório")
        from . import zeus_porta      # tardio: a porta importa a fila
        zeus_porta.fila(app, (category or (app.get("manifest") or {}).get("ai", {}).get("category") or app["name"]).lower(),
                        kind, caller, acao)
        from . import lei
        payload = lei.com_lei((category or (app.get("manifest") or {}).get("ai", {}).get("category")
                               or app["name"]).lower(), payload)
        if nvidia_api.eh_remoto(model) or claude_fila.eh_claude(model):
            return self._submit_expresso(app, kind=kind, model=model, payload=payload, title=title, caller=caller)
        from . import prometeu                # todo agente pede a LLM ao Prometeu ao chegar na fila
        pedido_de = model
        model = prometeu.llm_para_fila(app, kind, model, payload,
                                       (category or app["manifest"].get("ai", {}).get("category") or app["name"]).lower(), caller)
        self._check(app, model, provider="whisper" if kind == "transcribe" else "ollama")
        if kind != "transcribe" and is_heavy(model):
            audit.record("ai", "denied_heavy_model", app=app["name"], target=model, status="denied")
            raise QueueDenied(f"modelo '{model}' excede o teto de {MAX_ALLOWED_MODEL_SIZE_GB} GB do Mac")
        if kind != "transcribe":
            recusa = nao_rodam(_ollama_versao(self._http, self.ollama_url)).get(model)
            if recusa and model not in {m["name"] for m in self.installed_models()}:
                audit.record("ai", "denied_cannot_run", app=app["name"], target=model, status="denied",
                             error=recusa["motivo"])
                raise QueueDenied(f"modelo '{model}' não roda neste Mac: {recusa['motivo']} "
                                  "(veja GET /v1/ai/nao-rodam antes de escolher modelo)")
        category = (category or app["manifest"].get("ai", {}).get("category") or app["name"]).lower()
        prio = self._priority_for(app, category, priority)
        meta: dict = {"caller": caller} if caller else {}
        meta["modelo_pedido"] = pedido_de          # o que se pediu, para comparar com o que o Prometeu entregou
        if model != pedido_de:
            meta["prometeu"] = {"pedido": pedido_de, "entregue": model}
        prio, decisao = zeus.ajustar(app["name"], category, caller, prio)   # quem dá a prioridade é o Zeus
        if decisao:
            meta["zeus"] = decisao
        mapa = (app.get("manifest") or {}).get("ai", {}).get("acoes") or {}
        meta["acao"] = inferir_acao(kind, category, title, mapa, acao, model=model)
        if kind in ("generate", "chat"):
            opts = dict(payload.get("options") or {})
            asked = int(opts.get("num_ctx") or payload.get("num_ctx") or 4096)
            text = payload.get("prompt") or "".join(
                str(m.get("content", "")) for m in payload.get("messages") or [])
            n_imgs = _contar_imagens(payload)
            opts.setdefault("num_predict", DEFAULT_NUM_PREDICT)
            need = tokens_precisos(len(text), opts.get("num_predict"), model, imagens=n_imgs)
            ctx_max = self.model_context_max(model) if need > asked else None
            opts["num_ctx"] = fit_num_ctx(text, asked, opts.get("num_predict"), model=model, ctx_max=ctx_max, imagens=n_imgs)
            if ctx_max and need > int(ctx_max):
                audit.record("ai", "denied_too_long", app=app["name"], target=model, status="denied",
                             error=f"~{need} tokens > {ctx_max}")
                raise PedidoGrandeDemais(
                    f"pedido de ~{need} tokens (texto + resposta) não cabe no contexto máximo de {ctx_max} do "
                    f"modelo '{model}': o Ollama cortaria o começo do texto. Encurte o texto ou use outro modelo.")
            payload = {**payload, "options": opts}
            payload.pop("num_ctx", None)
            meta["num_ctx"] = opts["num_ctx"]
            meta["prompt_chars"] = len(text)
            if n_imgs:
                meta["imagens"] = n_imgs
        t = Task(priority=prio, seq=0, task_id=f"ai_{uuid.uuid4().hex[:12]}", app=app["name"],
                 category=category, title=(title or "")[:160], model=model, kind=kind, payload=payload,
                 auto_lifecycle=auto_lifecycle, meta=meta, queued_while_held=self._held())
        # O banco é a fonte da verdade (Felipe, 02/12/2026: "qualquer coisa tem que ser registrada no banco"):
        # grava o pedido inteiro ANTES de entrar na fila da memória; se o Gateway reiniciar, a fila volta do banco.
        db.garantir_modelo(model)
        db.execute("INSERT INTO ai_tasks(task_id,app,category,title,model,kind,priority,status,created_at,prompt_chars)"
                   " VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (t.task_id, t.app, category, t.title, model, kind, prio, "queued", t.created_at,
                    meta.get("prompt_chars")))
        db.execute("INSERT INTO ai_task_io(task_id,payload,meta,auto_lifecycle,gravado_em) VALUES(?,?,?,?,?)",
                   (t.task_id, json.dumps(payload, ensure_ascii=False, default=str),
                    json.dumps(meta, ensure_ascii=False, default=str), int(bool(auto_lifecycle)), time.time()))
        self._sem_prova(t)          # já entra marcado: não faz ninguém ceder a vez e a prova é pedida na hora
        with self._lock:
            self._seq += 1
            t.seq = self._seq
            heapq.heappush(self._heap, t)
            self._tasks[t.task_id] = t
            self._cond.notify_all()
        self._ensure_worker()
        audit.record("ai", "queued", app=app["name"], target=model, ref=t.task_id, kind=f"{category}:{meta['acao']}")
        return t

    def wait(self, task: Task, timeout: float) -> Any:
        """Espera o resultado. Tempo com a fila retida (pausa/VRAM) não conta contra o prazo."""
        remaining = float(timeout)
        while True:
            try:
                return task.future.result(timeout=1.0)
            except FutTimeout:
                if (self._held() or task.blocked_reason == "sem_prova") and task.status == "queued":
                    continue
                remaining -= 1.0
                if remaining <= 0:
                    raise

    # ---------- controle ----------
    def cancel(self, task_id: str, by_app: Optional[str] = None, *, reason: str = "cancelada") -> bool:
        resp_to_close = None
        with self._lock:
            t = self._tasks.get(task_id)
            if not t or t.status not in ("queued", "running"):
                return False
            if by_app and by_app not in ("admin", "cerbero") and t.app != by_app:
                return False
            was_queued = t.status == "queued"
            t.status = "cancelled"
            t.error = reason
            t.finished_at = time.time()
            if was_queued:
                self._heap = [x for x in self._heap if x.task_id != task_id]
                heapq.heapify(self._heap)
            else:
                resp_to_close = self._active_resp
        if resp_to_close is not None:
            try:
                resp_to_close.close()
            except Exception:  # noqa: BLE001
                pass
        if not t.future.done():
            t.future.set_exception(RuntimeError(reason))
        self._persist(t)
        audit.record("ai", "cancelled", app=t.app, ref=task_id, direction="admin", error=reason)
        return True

    def cancel_app(self, app_name: str) -> int:
        with self._lock:
            ids = [t.task_id for t in self._heap if t.app == app_name and t.status == "queued"]
        return sum(1 for i in ids if self.cancel(i))

    def clear(self) -> int:
        with self._lock:
            ids = [t.task_id for t in self._heap if t.status == "queued"]
        return sum(1 for i in ids if self.cancel(i))

    def reprioritize(self, task_id: str, priority: int) -> bool:
        with self._lock:
            t = self._tasks.get(task_id)
            if not t or t.status != "queued":
                return False
            t.priority = max(0, min(5, int(priority)))
            heapq.heapify(self._heap)
            self._cond.notify_all()
        audit.record("ai", "reprioritized", app=t.app, ref=task_id, kind=str(priority), direction="admin")
        return True

    def adiantar(self, agente: str) -> int:
        """O Zeus aprovou o agente: as tarefas dele que já esperam também passam na frente. Devolve quantas."""
        with self._lock:
            dele = [t for t in self._heap if t.status == "queued" and t.priority > zeus.PEDIDO
                    and zeus.agente_de(t.app, t.category, t.meta.get("caller")) == agente]
            for t in dele:
                t.meta["zeus"] = {"agente": agente, "antes": t.priority, "depois": zeus.PEDIDO, "motivo": "pedido aprovado"}
                t.priority = zeus.PEDIDO
            heapq.heapify(self._heap)
            self._cond.notify_all()
        for t in dele:
            db.execute("UPDATE ai_tasks SET priority=? WHERE task_id=?", (zeus.PEDIDO, t.task_id))
        return len(dele)

    def esperando(self) -> list[Task]:
        with self._lock:
            return [] if self._held() else [
                t for t in self._heap if t.status == "queued" and t.blocked_reason != "sem_prova"]

    def set_category_priorities(self, prios: dict) -> dict:
        with self._lock:
            self.category_priorities.update({k: int(v) for k, v in prios.items()})
            db.kv_set("ai_category_priorities", self.category_priorities)
        return dict(self.category_priorities)

    def pause(self, close_ollama: bool = False) -> None:
        with self._lock:
            self._paused = True
        audit.record("ai", "paused", direction="admin", kind="close_ollama" if close_ollama else None)
        if close_ollama:
            threading.Thread(target=self._close_ollama_when_idle, daemon=True).start()

    def resume(self) -> None:
        if self._ollama_closed:
            self._start_ollama()
            if self._ollama_closed:
                audit.record("ai", "resume_blocked", direction="admin", status="error",
                             error="Ollama não subiu ao retomar a fila; mantendo pausada")
                return
        with self._lock:
            self._paused = False
            self._marcar_progresso()
            self._cond.notify_all()
        audit.record("ai", "resumed", direction="admin")

    def freeze_vram(self) -> int:
        with self._lock:
            self._frozen = True
        n = self.evict_all()
        audit.record("ai", "vram_frozen", direction="admin", kind=str(n))
        return n

    def unfreeze_vram(self) -> None:
        with self._lock:
            self._frozen = False
            self._marcar_progresso()
            self._cond.notify_all()
        audit.record("ai", "vram_unfrozen", direction="admin")

    def evict(self, model: str) -> bool:
        try:
            r = self._http.post(f"{self.ollama_url}/api/generate", json={"model": model, "keep_alive": 0}, timeout=10)
            return r.status_code == 200
        except Exception:
            return False

    def evict_all(self, only_mine: bool = False) -> int:
        with self._lock:
            active_model = self._active.model if self._active is not None else None
        n = 0
        for m in self.loaded_models():
            name = m["name"]
            if not name or (only_mine and name not in self._mine):
                continue
            with self._lock:
                if self._active is not None and (self._active.model == name or active_model == name):
                    continue
            if self.evict(name):
                self._mine.discard(name)
                n += 1
        return n

    def _close_ollama_when_idle(self, max_wait_s: float = 1800):
        end = time.time() + max_wait_s
        while time.time() < end:
            with self._lock:
                if not self._held():
                    return
                if self._active is None:
                    break
            time.sleep(1)
        else:
            return
        subprocess.run(["osascript", "-e", 'tell application "Ollama" to quit'], capture_output=True, timeout=15)
        for _ in range(12):
            if not self.ollama_up():
                break
            time.sleep(0.5)
        if self.ollama_up():
            for pat in ("/Applications/Ollama.app/", "ollama serve", "llama-server"):
                subprocess.run(["pkill", "-TERM", "-f", pat], capture_output=True)
            for _ in range(6):
                if not self.ollama_up():
                    break
                time.sleep(0.5)
        if self.ollama_up():
            for pat in ("/Applications/Ollama.app/", "ollama serve", "llama-server"):
                subprocess.run(["pkill", "-KILL", "-f", pat], capture_output=True)
            time.sleep(0.5)
        self._ollama_closed = not self.ollama_up()
        audit.record("ai", "ollama_closed", direction="admin", status="ok" if self._ollama_closed else "error")

    def _start_ollama(self):
        subprocess.run(["open", "-g", "-j", "-a", "Ollama"], capture_output=True, timeout=15)
        for _ in range(20):
            if self.ollama_up():
                break
            time.sleep(1)
        origem = "app"
        if not self.ollama_up():
            import shutil
            bin_ollama = shutil.which("ollama")
            if not bin_ollama:
                for cand in ("/opt/homebrew/bin/ollama", "/usr/local/bin/ollama", "/Applications/Ollama.app/Contents/Resources/ollama"):
                    if os.path.isfile(cand) and os.access(cand, os.X_OK):
                        bin_ollama = cand
                        break
            if bin_ollama:
                origem = "serve_fallback"
                try:
                    subprocess.Popen(
                        [bin_ollama, "serve"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        stdin=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                except Exception:
                    pass
                for _ in range(25):
                    if self.ollama_up():
                        break
                    time.sleep(1)
        up = self.ollama_up()
        self._ollama_closed = not up
        audit.record("ai", "ollama_opened", direction="admin", kind=origem, status="ok" if up else "error")

    # ---------- pins e modelos ----------
    def pins(self) -> list[dict]:
        return db.query("SELECT app, model, reason, ts FROM ai_pins ORDER BY model")

    def pin(self, app: str, model: str, reason: str = "") -> None:
        db.garantir_modelo(model)
        db.execute("INSERT OR REPLACE INTO ai_pins(app,model,reason,ts) VALUES(?,?,?,?)", (app, model, reason, time.time()))
        audit.record("ai", "model_pinned", app=app, target=model)

    def unpin(self, app: str, model: str) -> None:
        db.execute("DELETE FROM ai_pins WHERE app=? AND model=?", (app, model))
        audit.record("ai", "model_unpinned", app=app, target=model)

    @staticmethod
    def _mesmo_modelo(a: str, b: str) -> bool:
        an = a[:-7] if a.endswith(":latest") else a
        bn = b[:-7] if b.endswith(":latest") else b
        if an == bn:
            return True
        if ":" not in an or ":" not in bn:
            return an.split(":")[0] == bn.split(":")[0]
        return False

    def is_protected(self, model: str, exclude_task: Optional[str] = None) -> tuple[bool, str]:
        for p in self.pins():
            if self._mesmo_modelo(p["model"], model):
                return True, f"pin de '{p['app']}' ({p['reason'] or 'sem motivo'})"
        with self._lock:
            for t in [self._active, *self._heap]:
                if t and t.task_id != exclude_task and t.status in ("queued", "running") and \
                        self._mesmo_modelo(t.model, model):
                    return True, f"em uso na fila ({t.task_id})"
        return False, ""

    USO_OUTRA_APP_DIAS = 7

    def usado_por_outra_app(self, model: str, app: str) -> Optional[str]:
        """Outra app declara o modelo no manifesto ou o usou na fila nos últimos 7 dias? (27/11/2026: a Copa do
        Falador apagava sobras de prova direto no Ollama e podia levar o phi4 do Investigador.)"""
        from . import registry
        nome = model.split(":latest")[0]
        for a in registry.all_apps():
            if a.get("name") == app:
                continue
            for m in ((a.get("manifest") or {}).get("ai") or {}).get("models") or []:
                if m != "*" and m.split(":latest")[0] == nome:
                    return f"declarado por '{a['name']}'"
        r = db.one("SELECT app FROM ai_tasks WHERE model IN (?, ?) AND app != ? AND created_at > ? LIMIT 1",
                   (model, nome, app, time.time() - self.USO_OUTRA_APP_DIAS * 86400))
        return f"usado por '{r['app']}' nos últimos {self.USO_OUTRA_APP_DIAS} dias" if r else None

    def delete_model(self, model: str, exclude_task: Optional[str] = None,
                     app: Optional[str] = None, forcar: bool = False) -> tuple[bool, str]:
        """forcar=True (só a faxina de disco, 02/12/2026 — "precisamos ter espaço em disco SEMPRE"): passa por cima de pin
        e de "usado por outra app", porque o Gateway baixa de novo sob demanda. Nunca apaga core nem o que está na fila."""
        if nvidia_api.eh_remoto(model):
            return False, "arma da nuvem (NVIDIA): não fica no disco"
        if forcar:
            prot, why = self.is_protected(model, exclude_task)
            if prot and (not why.startswith("pin de") or "embed" in model):
                audit.record("ai", "model_delete_denied", app=app, target=model, status="denied", error=why)
                return False, why
            prot, why = False, ""
        else:
            prot, why = self.is_protected(model, exclude_task)
        if not prot and app:
            outra = self.usado_por_outra_app(model, app)
            prot, why = bool(outra), outra or ""
        if prot:
            audit.record("ai", "model_delete_denied", app=app, target=model, status="denied", error=why)
            return False, why
        self.evict(model)
        try:
            r = self._http.request("DELETE", f"{self.ollama_url}/api/delete", json={"name": model}, timeout=30)
            ok = r.status_code == 200
        except Exception as e:
            return False, str(e)
        if r.status_code == 404:
            return False, "não está no SSD"
        audit.record("ai", "model_deleted", target=model, status="ok" if ok else "error")
        return ok, "" if ok else "Ollama recusou"

    def _ssd_cooldown_motivo(self, model: str, precisa_alvo: Optional[float] = None) -> Optional[str]:
        """Retorna motivo se este modelo (ou alvo >= ao que já falhou) está em cooldown recente de SSD."""
        from . import disco
        alvo = float(precisa_alvo) if precisa_alvo is not None else (disco.estimar_gb(model) + disco.RESERVA_MODELO_GB + 0.5)
        cur_gb = shutil.disk_usage("/").free / 1024 ** 3
        agora = time.time()
        ssd_fails = getattr(self, "_ssd_pull_fail", {})
        prev_ts, prev_gb = ssd_fails.get(model, (0.0, 0.0))
        if prev_ts and (agora - prev_ts) < self.SSD_COOLDOWN_S and cur_gb < prev_gb + 0.5:
            return f"faxina do SSD em cooldown ({cur_gb:.1f} GB livres; aguarde liberar espaço para '{model}')"
        if ssd_fails:
            alvo_ts, alvo_gb, min_alvo = getattr(self, "_ssd_pull_fail_alvo", (0.0, 0.0, 0.0))
            if alvo_ts and (agora - alvo_ts) < self.SSD_COOLDOWN_S and cur_gb < alvo_gb + 0.5 and alvo >= min_alvo:
                return f"faxina do SSD em cooldown ({cur_gb:.1f} GB livres; aguarde liberar espaço para '{model}')"
        return None

    def pull(self, model: str) -> tuple[bool, str]:
        if nvidia_api.eh_remoto(model):
            return True, "arma da nuvem (NVIDIA): nada a baixar"
        if is_heavy(model):
            return False, f"'{model}' excede o teto de {MAX_ALLOWED_MODEL_SIZE_GB} GB"
        recusa = nao_rodam(_ollama_versao(self._http, self.ollama_url)).get(model)
        if recusa:
            # antes de chamar a faxina do SSD: a falha é certa e a faxina tiraria modelos à toa
            return False, f"'{model}' não roda neste Mac: {recusa['motivo']}"
        # o processo não para por disco: antes de baixar, checa o volume REAL onde os modelos do Ollama ficam
        # (se ~/.ollama/models apontar para pen-drive/volume externo como /Volumes/Opa, mede o espaço nele!)
        from . import disco, hestia
        vol_mod = hestia.espaco_modelos_ollama()
        if vol_mod.get("externo"):
            if not vol_mod.get("montado", True):
                return False, f"volume externo dos modelos não está montado ({vol_mod.get('caminho')})"
            precisa_ext = round(max(2.0, disco.estimar_gb(model) + 2.0), 1)
            livre_ext = float(vol_mod.get("livre_gb") or 0.0)
            if livre_ext < precisa_ext:
                return False, f"volume externo ({vol_mod.get('caminho')}) com {livre_ext:.1f} GB livres (precisa {precisa_ext:.1f} GB)"
        else:
            ssd_lock = self.__dict__.setdefault("_ssd_pull_lock", threading.Lock())
            ssd_fails = self.__dict__.setdefault("_ssd_pull_fail", {})
            est_gb = disco.estimar_gb(model)
            precisa_alvo = est_gb + disco.RESERVA_MODELO_GB + 0.5
            with ssd_lock:
                mot_cd = self._ssd_cooldown_motivo(model, precisa_alvo)
                if mot_cd:
                    return False, mot_cd
                resultado = disco.garantir_download(est_gb, self, motivo=f"baixar {model}")
                free_gb = resultado.get("livre_gb", shutil.disk_usage("/").free / 1024 ** 3)
                # o piso de MIN_FREE_DISK_GB é o que sobra DEPOIS do download (garantir_download já mira
                # modelo + RESERVA_GB + 0.5): com ok=True o espaço é suficiente, e exigir piso extra travava
                # modelos pequenos (nomic-embed-text, 21/12: 14.6 GB livres viraram erro crítica no Tártaro)
                if not resultado.get("ok"):
                    agora_cd = time.time()
                    ssd_fails[model] = (agora_cd, float(free_gb))
                    prev_ts, prev_gb, prev_alvo = self.__dict__.get("_ssd_pull_fail_alvo", (0.0, 0.0, 0.0))
                    if not prev_ts or (agora_cd - prev_ts) >= self.SSD_COOLDOWN_S or precisa_alvo < prev_alvo or free_gb < prev_gb - 0.5:
                        self._ssd_pull_fail_alvo = (agora_cd, float(free_gb), float(precisa_alvo))
                    if not resultado.get("ok"):
                        feito = "; ".join(resultado.get("feito", [])) or "nada foi liberado"
                        return False, f"faxina do SSD não conseguiu liberar espaço suficiente: {feito} (livre: {free_gb:.1f} GB, precisa: {precisa_alvo:.1f} GB)"
                    return False, f"SSD com {free_gb:.1f} GB livres (mínimo {MIN_FREE_DISK_GB}) mesmo depois da faxina"
                ssd_fails.pop(model, None)
                prev_alvo = self.__dict__.get("_ssd_pull_fail_alvo", (0.0, 0.0, 0.0))[2]
                if prev_alvo and precisa_alvo >= prev_alvo:
                    self._ssd_pull_fail_alvo = (0.0, 0.0, 0.0)
        self._pulling = True
        # cada download tem o seu progresso (03/12/2026: dois pulls ao mesmo tempo — um terminava, zerava o campo
        # e o outro quebrava com "'NoneType' object has no attribute 'update'")
        prog = {"model": model, "inicio": time.time(), "pct": 0.0, "gb": None, "status": "começando"}
        self._baixando = prog
        # todos os downloads em andamento: o painel mostra cada um caindo de paraquedas (não só o último)
        self.__dict__.setdefault("_baixando_todos", {})[model] = prog
        audit.record("ai", "model_pull_started", target=model, status="ok")
        try:
            with self._http.stream("POST", f"{self.ollama_url}/api/pull", json={"name": model, "stream": True},
                                   timeout=httpx.Timeout(3600, connect=5)) as r:
                last = {}
                for line in r.iter_lines():
                    if line:
                        last = json.loads(line)
                        if last.get("total"):   # para o painel: o modelo "caindo de paraquedas" até a fila
                            prog.update(pct=round(100 * (last.get("completed") or 0) / last["total"], 1),
                                                  gb=round(last["total"] / 2**30, 2), status=last.get("status", ""))
                        if last.get("error"):
                            _lembrar_recusa(model, last["error"], _ollama_versao(self._http, self.ollama_url))
                            return False, last["error"]
                ok = last.get("status") == "success"
        except Exception as e:
            _lembrar_recusa(model, str(e), _ollama_versao(self._http, self.ollama_url))
            return False, str(e)
        finally:
            if self.__dict__.get("_baixando_todos", {}).get(model) is prog:
                del self._baixando_todos[model]
            if self._baixando is prog:        # outro download que começou depois continua aparecendo
                self._pulling = False
                self._baixando = None
        audit.record("ai", "model_pulled", target=model, status="ok" if ok else "error")
        return ok, ""

    PULL_TENTATIVAS = 4
    PULL_ESPERA_S = 15.0
    OLLAMA_AUTO_COOLDOWN_S = 60.0

    def _garantir_ollama_vivo(self) -> bool:
        """Se o Ollama caiu sozinho (não fechado por pausa nem modo calor), tenta religar antes de falhar/baixar."""
        if getattr(self, "_paused", False) or getattr(self, "_ollama_closed", False):
            return False
        if self.ollama_up():
            return True
        from . import talos_calor
        if talos_calor.ativo():
            return False
        agora = time.time()
        ultimo = float(self.__dict__.get("_ollama_auto_ts", 0.0))
        if agora - ultimo < self.OLLAMA_AUTO_COOLDOWN_S:
            return False
        self._ollama_auto_ts = agora
        if not macmem.ativo():
            return False
        audit.record("ai", "ollama_autorestart", direction="admin", status="ok")
        self._start_ollama()
        return self.ollama_up()

    def _ensure_model(self, t: Task) -> str:
        names = {m["name"] for m in self.installed_models()}
        if not names and getattr(self, "_http", None) is not None and not self.ollama_up():
            if self._garantir_ollama_vivo():
                names = {m["name"] for m in self.installed_models()}
            if not names and not self.ollama_up():
                raise RuntimeError("Ollama fora do ar (Connection refused); abortando download falso")
        if t.model in names:
            return t.model
        if f"{t.model}:latest" in names:
            return f"{t.model}:latest"
        same_base = sorted(n for n in names if n.split(":")[0] == t.model.split(":")[0])
        if ":" not in t.model and same_base:
            return same_base[0]
        # 04/12/2026: o registro do Ollama (R2 da Cloudflare) cai de vez em quando ("connection reset by peer",
        # "max retries exceeded") e o vídeo do Falador perdia o roteirista/juiz. Erro de rede tenta de novo (o Ollama
        # continua o download de onde parou); erro de verdade (não existe, versão) falha na hora.
        if t.kind != "embed" and not zeus.libera_download(t.app, t.category, (t.meta or {}).get("caller")):
            from . import arena_prometeu
            if not arena_prometeu.tem_todas_as_provas(t.model):
                audit.record("ai", "model_pull_denied", app=t.app, target=t.model, status="denied", error="sem prioridade do Zeus")
                raise RuntimeError(f"modelo '{t.model}' não está no SSD, não tem as 6 provas e quem pediu não tem "
                                   "prioridade do Zeus para baixar")
        for tentativa in range(1, self.PULL_TENTATIVAS + 1):
            ok, why = self.pull(t.model)
            if ok or tentativa == self.PULL_TENTATIVAS or not any(p in str(why).lower() for p in _REDE + ("reset",)):
                break
            audit.record("ai", "model_pull_retry", target=t.model, status="warn",
                         error=f"tentativa {tentativa}: {str(why)[:150]}")
            time.sleep(self.PULL_ESPERA_S * tentativa)
        if not ok:
            raise RuntimeError(f"modelo '{t.model}' não instalado e o download falhou: {why}")
        t.meta["pulled"] = True
        return t.model

    # ---------- execução ----------
    def _execute(self, t: Task, model: str) -> Any:
        if nvidia_api.eh_remoto(model) or claude_fila.eh_claude(model):
            # roda em paralelo à fila local (pista expressa): não ocupa o "ao vivo" de quem está no Mac
            data = (claude_fila.executar(t.kind, model, t.payload) if claude_fila.eh_claude(model)
                    else modelos_api.executar(t.kind, model, t.payload) if modelos_api.eh_api(model)
                    else nvidia_api.executar(t.kind, model, t.payload, http=self._http))
            t.meta["eval_count"] = data.get("eval_count")
            t.meta["prompt_eval_count"] = data.get("prompt_eval_count")
            return data
        if t.kind == "transcribe":
            from . import whisper
            self._aovivo = {
                "task_id": t.task_id, "app": t.app, "model": model, "acao": t.meta.get("acao"),
                "tail": "(transcrevendo áudio no Whisper…)", "chars": 0, "pedacos": 0,
                "inicio": t.started_at, "ts": time.time(),
            }
            self._aovivo_wall = time.time()
            self._aovivo_mono = time.monotonic()
            out = whisper.transcrever(model, t.payload)
            t.meta["audio_chars"] = len(out.get("text", ""))
            return out
        if t.kind == "embed":
            texts = t.payload.get("input") or []
            r = self._http.post(f"{self.ollama_url}/api/embed", json={"model": model, "input": texts}, timeout=300)
            if r.status_code == 200 and len(r.json().get("embeddings", [])) == len(texts):
                return r.json()["embeddings"]
            out = []
            for tx in texts:
                fb = self._http.post(f"{self.ollama_url}/api/embeddings", json={"model": model, "prompt": tx},
                                     timeout=120)
                fb.raise_for_status()
                out.append(fb.json().get("embedding", []))
            return out
        endpoint = "/api/chat" if t.kind == "chat" else "/api/generate"
        body = {**t.payload, "model": model, "stream": True}
        data = self._stream(t, endpoint, body, model)
        t.meta["eval_count"] = data.get("eval_count")
        t.meta["prompt_eval_count"] = data.get("prompt_eval_count")
        ctx = int(((body.get("options") or {}).get("num_ctx")) or 0)
        lidos = int(data.get("prompt_eval_count") or 0)
        if ctx and lidos >= ctx * 0.95:
            # O pedido encheu o contexto: o Ollama cortou o texto e/ou a resposta saiu pela metade. Devolver isso
            # como sucesso fez o Falador gravar roteiros fora do assunto e JSON vazio (30/11 e 01/12/2026).
            # (Com cache de prefixo o Ollama conta menos, nunca mais: não há falso positivo.)
            raise PedidoGrandeDemais(
                f"o pedido encheu o contexto de {ctx} tokens de '{model}' ({lidos} lidos): o texto foi cortado e a "
                f"resposta não cabe. Encurte o texto (ex.: tire links) ou use um modelo com contexto maior.")
        return data

    # Falador, 03/12/2026: o Diretor de Animação (P1) esperou 11 min atrás de um julgar de 15 min do Investigador
    # (P4) e o vídeo caiu no plano B em 6 de 12. Tarefa de fundo (P4/P5) cede a vez a pedido urgente (P0/P1) que
    # está esperando: o Gateway corta a geração e põe a de fundo de volta na fila. Cada tarefa cede no máximo
    # CEDER_MAX vezes (não fica sem andar) e só depois de rodar CEDER_APOS_S (não corta o que mal começou).
    CEDER_FUNDO = 4
    CEDER_URGENTE = 1
    CEDER_APOS_S = 30.0
    CEDER_MAX = 2

    def _deve_ceder(self, t: Task) -> bool:
        if t.priority < self.CEDER_FUNDO or int(t.meta.get("cedeu", 0)) >= self.CEDER_MAX:
            return False
        if not t.started_at or time.time() - t.started_at < self.CEDER_APOS_S:
            return False
        with self._lock:
            return any(q.status == "queued" and q.priority <= self.CEDER_URGENTE and q.category not in self.NAO_TOMA_A_VEZ
                       and q.blocked_reason != "sem_prova"
                       for q in self._heap)

    # Quíron, 21/12/2026: o Mac travou com o phi4 (10 GB presos) rodando e a fila sem poder ejetar nada.
    NAO_TOMA_A_VEZ = ("odisseu", "atlas")   # agente interno espera a tarefa acabar; o corte é para o vídeo
    FREIO_MAX = 2
    FREIO_RESPIRO_S = 60.0
    GRANDE_GB, GRANDE_ESPERA_S = 5.0, 600.0
    TEMP_RESPIRO_C, RESPIRO_CALOR_S = 86.0, 15.0

    def _sem_prova(self, t: Task) -> bool:
        """Modelo local sem nota espera a prova (Felipe, 30/12/2026); os outros pedidos passam na frente."""
        falta: list[str] = []
        if (os.environ.get("GATEWAY_TRAVA_SEM_PROVA", "1") != "0" and t.kind in ("generate", "chat")
                and not nvidia_api.eh_remoto(t.model)):
            from . import arena_prometeu
            falta = arena_prometeu.falta_prova(t.model, t.category)
            if falta:
                t.blocked_reason = "sem_prova"
                arena_prometeu.provar_ja(t.model, falta)
        if not falta and t.blocked_reason == "sem_prova":
            t.blocked_reason = None
        return bool(falta)

    def _segurado(self, t: Task) -> bool:
        """Não pode começar agora: sem prova, falta memória, ou modelo grande esperando o swap baixar depois do freio."""
        if self._sem_prova(t):
            return True
        if getattr(t, "blocked_reason", None) == "waiting_memory":
            return True
        if time.time() >= self._grandes_esperam_ate or t.kind == "transcribe":
            return False
        if t.model not in self._grandes and f"{t.model}:latest" not in self._grandes:
            return False
        return float(macmem.estado().get("swap_gb") or 0.0) >= self.SWAP_PERIGO_GB

    SOZINHO_ESPERA_S = 30.0

    def _deixar_sozinho(self, t: Task, model: str) -> bool:
        """Cérbero (Felipe, 22/12/2026): um modelo por vez. Só passa depois de CONFERIR no Ollama que os outros saíram,
        inclusive os que não foram carregados pela fila. False = outro não saiu; a tarefa volta e tenta de novo."""
        fim, vistos = time.monotonic() + self.SOZINHO_ESPERA_S, set()
        while True:
            try:
                r = self._http.get(f"{self.ollama_url}/api/ps", timeout=3)
                outros = [m["name"] for m in r.json().get("models", []) if m.get("name") and m["name"] not in (model, f"{model}:latest")]
            except (httpx.TimeoutException, ValueError):
                outros = None                 # não respondeu: não dá para afirmar que está vazio
            except httpx.HTTPError:
                return True                   # Ollama fora do ar: não há modelo carregado
            if outros == []:
                if vistos:
                    audit.record("ai", "um_modelo_por_vez", app=t.app, target=model, ref=t.task_id,
                                 error="saiu antes: " + ", ".join(sorted(vistos)))
                return True
            for nome in outros or []:
                vistos.add(nome)
                self.evict(nome)
                self._mine.discard(nome)
            if t.status == "cancelled":
                raise RuntimeError("cancelada")
            if time.monotonic() >= fim:
                audit.record("ai", "segundo_modelo_barrado", app=t.app, target=model, ref=t.task_id, status="denied",
                             error="ainda na memória: " + (", ".join(outros) if outros else "o Ollama não respondeu"))
                return False
            time.sleep(0.5)

    def _voltar_a_esperar(self, t: Task, porque: str) -> None:
        t.status, t.blocked_reason = "queued", "waiting_memory"
        t.mem_wait_start = t.mem_wait_start or time.time()
        t.meta["mem_retry_at"] = time.time() + 8.0
        t.meta["memoria"] = porque

    def frear(self, teto: bool = False) -> Optional[str]:
        """Pede para cortar a tarefa local que está rodando, soltar o modelo e devolver a tarefa para a fila.
        `teto`: swap no limite do travamento; corta mesmo quem já foi freado FREIO_MAX vezes e segura os modelos grandes."""
        with self._lock:
            t = self._active
            if t is None or t.kind == "transcribe" or nvidia_api.eh_remoto(t.model):
                return None
            if int(t.meta.get("freios", 0)) >= self.FREIO_MAX and not teto:
                return None
            if teto:
                t.meta["freio_teto"] = True
            t.meta["freios"] = int(t.meta.get("freios", 0)) + 1
            t.meta["freio_pedido"] = True
        threading.Thread(target=self._garantir_freio, args=(t,), daemon=True, name="freio").start()
        return t.task_id

    FREIO_PRAZO_S = 8.0

    def _garantir_freio(self, t: Task) -> None:
        """O corte normal só acontece quando o modelo solta a próxima palavra. Lendo um texto longo, ou com o Mac engasgado,
        isso levou 153 s em 22/12/2026. Passou do prazo: encerra o processo do modelo, e a memória volta na hora."""
        time.sleep(self.FREIO_PRAZO_S)
        with self._lock:
            if self._active is not t or not t.meta.get("freio_pedido"):
                return
            n = macmem.encerrar_modelos()
        audit.record("talos", "freio_forcado", app=t.app, target=t.model, ref=t.task_id, kind=str(n))

    RECARGA_ESPERA_S = 2.0

    def _stream(self, t: Task, endpoint: str, body: dict, model: str) -> dict:
        """Chama o Ollama em streaming e monta a MESMA resposta do modo sem streaming. Enquanto gera, guarda só em
        memória o fim do texto (para o painel admin mostrar o que o modelo está fazendo). Nada disso é persistido."""
        url = f"{self.ollama_url}{endpoint}"
        for tentativa in (1, 2):
            with self._http.stream("POST", url, json=body) as r:
                self._active_resp = r
                try:
                    if r.status_code >= 400:
                        r.read()
                        err = r.text
                        if r.status_code == 400 and body.get("format") and tentativa == 1 and any(
                                k in err.lower() for k in ("format", "json", "grammar", "schema", "template")):
                            body = {k: v for k, v in body.items() if k != "format"}
                            continue
                        try:
                            msg = json.loads(err).get("error", err)
                        except Exception:
                            msg = err
                        raise RuntimeError(f"Ollama {r.status_code} [{model}]: {str(msg)[:300]}")
                    partes: list[str] = []
                    pensou: list[str] = []
                    tools: list = []
                    final: dict = {}
                    n = 0
                    recarregar = False
                    for linha in r.iter_lines():
                        if t.status == "cancelled":
                            raise RuntimeError(t.error or "cancelada")
                        if t.meta.get("freio_pedido") or self._deve_ceder(t):
                            raise Interrompida(t.task_id)   # fechar o stream faz o Ollama parar de gerar
                        if not linha:
                            continue
                        ch = json.loads(linha)
                        if ch.get("error"):
                            if tentativa == 1 and "server is shutting down" in str(ch["error"]).lower():
                                recarregar = True
                                break
                            raise RuntimeError(f"Ollama [{model}]: {str(ch['error'])[:300]}")
                        if t.kind == "chat":
                            msg = ch.get("message") or {}
                            partes.append(msg.get("content") or "")
                            if msg.get("thinking"):
                                pensou.append(msg["thinking"])
                            if msg.get("tool_calls"):
                                tools.extend(msg["tool_calls"])
                        else:
                            partes.append(ch.get("response") or "")
                            if ch.get("thinking"):
                                pensou.append(ch["thinking"])
                        n += 1
                        final = ch
                        if n % 3 == 0 or ch.get("done"):
                            texto = "".join(partes)
                            self._aovivo = {"task_id": t.task_id, "app": t.app, "model": model, "acao": t.meta.get("acao"),
                                            "tail": texto[-1500:], "chars": len(texto), "pedacos": n,
                                            "pensando": ("".join(pensou))[-300:] if pensou and not texto else "",
                                            "inicio": t.started_at, "ts": time.time()}
                            self._aovivo_wall = time.time()
                            self._aovivo_mono = time.monotonic()
                    if recarregar:
                        # o modelo foi descarregado com o pedido em andamento (evict_all solta a trava antes do POST):
                        # não é falha do pedido; o Ollama carrega de novo (Tártaro, 22/12/2026)
                        log.warning("fila: %s saiu da memória durante %s; pedindo de novo", model, t.task_id)
                        time.sleep(self.RECARGA_ESPERA_S)
                        continue
                    texto = "".join(partes)
                    out = {k: v for k, v in final.items() if k not in ("response", "message", "thinking")}
                    if t.kind == "chat":
                        m = {"role": "assistant", "content": texto}
                        if pensou:
                            m["thinking"] = "".join(pensou)
                        if tools:
                            m["tool_calls"] = tools
                        out["message"] = m
                    else:
                        out["response"] = texto
                        if pensou:
                            out["thinking"] = "".join(pensou)
                    out.setdefault("done", True)
                    return out
                finally:
                    self._active_resp = None
        raise RuntimeError(f"Ollama [{model}]: sem resposta")

    def ao_vivo(self) -> Optional[dict]:
        """O que a tarefa ativa está gerando agora (só memória, só para o painel admin)."""
        with self._lock:
            ativo = self._active
        av = getattr(self, "_aovivo", None)
        if not ativo or not av or av.get("task_id") != ativo.task_id:
            if ativo and ativo.kind == "embed":
                textos = ativo.payload.get("input") or []
                return {"task_id": ativo.task_id, "app": ativo.app, "model": ativo.model, "acao": ativo.meta.get("acao"),
                        "entradas": [str(x)[:90] for x in textos[:8]], "total": len(textos)}
            return {"task_id": ativo.task_id, "app": ativo.app, "model": ativo.model, "acao": ativo.meta.get("acao"),
                    "tail": "", "chars": 0, "pedacos": 0} if ativo else None
        return av

    def _escolher_proxima_no_lock(self) -> Optional[Task]:
        """Seleciona a próxima tarefa do heap evitando deadlock de `waiting_memory` e head-of-line blocking."""
        agora = time.time()
        expiradas = []
        vivas = []
        for t in self._heap:
            if getattr(t, "blocked_reason", None) == "waiting_memory":
                if t.mem_wait_start and (agora - t.mem_wait_start) > MAX_WAIT_S:
                    expiradas.append(t)
                    continue
                retry_at = float(t.meta.get("mem_retry_at") or 0)
                if agora >= retry_at:
                    e = macmem.estado()
                    precisa = float(t.meta.get("precisa_gb") or 0)     # modelo grande só volta quando passa na porta
                    if e.get("nivel", 0) < macmem.CRITICO and e.get("livre_gb", 0) >= 4.0 and (
                            precisa <= self.GRANDE_GB or self._cabe_apertado(e, precisa, self._esperou_memoria(t))):
                        t.blocked_reason = None
            vivas.append(t)
        if expiradas:
            self._heap = vivas
            heapq.heapify(self._heap)
            for t in expiradas:
                t.status = "failed"
                t.error = f"timeout esperando memória (> {MAX_WAIT_S // 60} min)"
                t.finished_at = agora
                self._persist(t)
                audit.record("ai", "timeout_memoria", app=t.app, target=t.model, ref=t.task_id,
                             status="failed", error=t.error)
                try:
                    from . import tartaro
                    opts = t.payload.get("options") if isinstance(t.payload.get("options"), dict) else {}
                    dur = round(t.finished_at - t.started_at, 3) if t.finished_at and t.started_at else None
                    pchars = len(str(t.payload.get("prompt") or "")) if isinstance(t.payload, dict) and t.payload.get("prompt") else None
                    tartaro.registrar_erro(
                        origem="ai_queue",
                        agente=t.meta.get("caller") or t.category,
                        app=t.app,
                        modelo=t.model,
                        task_id=t.task_id,
                        acao_origem=f"{t.category}:{t.meta.get('acao', 'timeout_memoria')}",
                        erro_bruto=t.error,
                        prompt_chars=pchars,
                        num_ctx=opts.get("num_ctx"),
                        duracao_s=dur,
                    )
                except Exception:
                    pass
                if not t.future.done():
                    t.future.set_exception(RuntimeError(t.error))
        if not self._heap:
            return None
        if not self._segurado(self._heap[0]):
            escolhida = self._heap[0]
        else:
            # Anti head-of-line blocking: procura tarefa de maior prioridade que não esteja bloqueada por RAM
            ordenadas = sorted(self._heap)
            escolhida = next((t for t in ordenadas if not self._segurado(t)), None)
            if escolhida is None:
                return None
        # Afinidade de modelo na mesma prioridade: evita ping-pong (ex. embed vs 14b em P-1) sem furar prioridades
        if self._last_model and escolhida.model != self._last_model:
            mesmo_modelo = [
                t for t in self._heap
                if t.priority == escolhida.priority and t.model == self._last_model and not self._segurado(t)
            ]
            if mesmo_modelo:
                escolhida = min(mesmo_modelo)
        self._heap.remove(escolhida)
        heapq.heapify(self._heap)
        return escolhida

    def _loop(self):
        while True:
            try:
                with self._cond:
                    while self._held() or not self._heap:
                        self._cond.wait(timeout=2.0)
                    # Destrava tarefas waiting_memory quando RAM voltou ou deixa tarefa menor passar (anti-HOL blocking)
                    t = self._escolher_proxima_no_lock()
                    if t is None:
                        self._cond.wait(timeout=3.0)
                        continue
                    if t.status == "cancelled":
                        continue
                    t.status = "running"
                    t.started_at = time.time()
                    t._run_wall = t.started_at
                    t._run_mono = time.monotonic()
                    self._active = t
                db.execute("UPDATE ai_tasks SET status='running', started_at=? WHERE task_id=?", (t.started_at, t.task_id))
                model = t.model
                exc: Optional[BaseException] = None
                devolver = False
                adiada = False
                try:
                    # arma da nuvem (NVIDIA, 18/12/2026): nada roda nem baixa no Mac, então não ejeta, não baixa e não
                    # espera memória; o resto (ordem, prioridade, registro, Tártaro) é igual
                    remoto = nvidia_api.eh_remoto(t.model)
                    if self._last_model and self._last_model != t.model and not remoto:
                        self.evict_all(only_mine=not self.exclusive_ollama)
                    # transcrição roda no Whisper (MLX), não no Ollama: não há modelo do Ollama para garantir
                    model = t.model if (t.kind == "transcribe" or remoto) else self._ensure_model(t)
                    if not remoto and not self._deixar_sozinho(t, model):
                        self._voltar_a_esperar(t, "esperando o outro modelo sair da memória")
                    elif not remoto and macmem.ativo() and (t.kind != "transcribe" or self._reservas_ativas()):
                        self._guardar_memoria(t, model)
                    # Se a tarefa foi bloqueada esperando memória, não executa: devolve para a fila sem resolver o future
                    if t.status == "queued" and t.blocked_reason == "waiting_memory":
                        adiada = True
                        with self._cond:
                            heapq.heappush(self._heap, t)
                            self._active = None
                            self._cond.notify_all()
                        db.execute("UPDATE ai_tasks SET status='queued' WHERE task_id=?", (t.task_id,))
                        time.sleep(2)
                        continue
                    if not remoto:
                        self._last_model = model
                        self._mine.add(model)
                    t.result = self._execute(t, model)
                    t.status = "completed"
                except Interrompida:
                    devolver = True
                except Exception as e:  # noqa: BLE001
                    if (t.meta.get("freio_pedido")
                            or ((self._paused or self._ollama_closed) and "ollama fora do ar" in str(e).lower())) and t.status != "cancelled":
                        devolver = True      # o freio ou pausa fechou o modelo: a tarefa não falhou, volta para a fila
                    else:
                        if t.status != "cancelled":
                            t.status = "failed"
                            t.error = str(e)[:500]
                        exc = e
                finally:
                    if devolver:
                        self._devolver(t, model)
                    elif adiada:
                        pass
                    else:
                        self._registrar_fim(t, model, exc)
                        self._aovivo = None
                        self._after(t, model)
                        with self._lock:
                            self._active = None
                            self._marcar_progresso()
                        self._gc()
            except Exception:  # noqa: BLE001
                log.exception("erro no loop da fila")
                time.sleep(1)

    def _registrar_fim(self, t: Task, model: str, exc: Optional[BaseException]) -> None:
        """Lastro de toda tarefa que terminou: banco, auditoria, Tártaro (se falhou) e quem espera é liberado."""
        t.finished_at = time.time()
        try:
            self._persist(t)
            acao_audit = "executed" if t.status == "completed" else ("cancelled" if t.status == "cancelled" else "failed")
            audit.record("ai", acao_audit, app=t.app,
                         target=model, ref=t.task_id, kind=f"{t.category}:{t.meta.get('acao', 'pensar')}", status=t.status,
                         error=t.error, latency_ms=int((t.finished_at - t.started_at) * 1000))
            if t.status == "failed":
                try:
                    from . import tartaro
                    opts = t.payload.get("options") if isinstance(t.payload.get("options"), dict) else {}
                    dur = round(t.finished_at - t.started_at, 3) if t.finished_at and t.started_at else None
                    pchars = len(str(t.payload.get("prompt") or "")) if isinstance(t.payload, dict) and t.payload.get("prompt") else None
                    tartaro.registrar_erro(
                        origem="ai_queue",
                        agente=t.meta.get("caller") or t.category,
                        app=t.app,
                        modelo=model,
                        task_id=t.task_id,
                        acao_origem=f"{t.category}:{t.meta.get('acao', 'pensar')}",
                        erro_bruto=t.error,
                        prompt_chars=pchars,
                        num_ctx=opts.get("num_ctx"),
                        duracao_s=dur,
                    )
                except Exception:
                    pass
        finally:
            # quem espera é liberado já com a tarefa gravada; ejetar/apagar modelo vem depois
            if not t.future.done():
                if exc is None:
                    t.future.set_result(t.result)
                else:
                    t.future.set_exception(exc)

    def _devolver(self, t: Task, model: str) -> None:
        """Tarefa que cedeu a vez volta para a fila com a mesma prioridade e ordem; quem chamou continua esperando."""
        agora_d = time.time()
        if t.meta.pop("freio_pedido", None):
            self.evict(model)
            self._respiro_ate = agora_d + self.FREIO_RESPIRO_S
            teto_freio = bool(t.meta.pop("freio_teto", None))
            esgotou_freios = int(t.meta.get("freios", 0)) >= self.FREIO_MAX
            if teto_freio or esgotou_freios:
                grandes = {m["name"] for m in self.installed_models() if m["size_gb"] > self.GRANDE_GB}
                if teto_freio or model in grandes or float(t.meta.get("precisa_gb") or 0) > self.GRANDE_GB:
                    with self._lock:
                        self._grandes, self._grandes_esperam_ate = grandes | {model}, agora_d + self.GRANDE_ESPERA_S
                    t.meta["memoria"] = (
                        "freada no teto de swap: espera baixar" if teto_freio
                        else "freada 2 vezes: modelo grande espera o swap baixar"
                    )
        t.meta["cedeu"] = int(t.meta.get("cedeu", 0)) + 1
        rodou = int(agora_d - (t.started_at or agora_d))
        t.status, t.started_at = "queued", None
        t.meta["requeued_at"] = agora_d
        t.mem_wait_start = None                 # já rodou: a espera por memória conta de novo do zero
        t._ref_wall = agora_d
        t._ref_mono = time.monotonic()
        db.execute("UPDATE ai_tasks SET status='queued', started_at=NULL WHERE task_id=?", (t.task_id,))
        audit.record("ai", "cedeu_a_vez", app=t.app, target=model, ref=t.task_id, kind=t.category,
                     error=f"rodou {rodou}s; volta para a fila ({t.meta['cedeu']}/{self.CEDER_MAX})")
        self._aovivo = None
        with self._cond:
            heapq.heappush(self._heap, t)         # antes do _after: na fila, o modelo dela não sai do disco
            self._active = None
            self._marcar_progresso()
            self._cond.notify_all()
        self._after(t, model)

    # ---------- guardião de memória do Mac ----------
    GUARDA_ESPERA_S = 90

    @staticmethod
    def teto_ctx(disco_gb: float) -> Optional[int]:
        """Contexto máximo para o modelo caber inteiro na GPU deste Mac (16 GB). Em 27/11/2026 o phi4 (9 GB) com
        num_ctx 16384 ocupou 14.4 GB, 2.6 GB foram para a CPU e cada tarefa levou 75-90 min, parando a fila toda."""
        if disco_gb >= 8:
            return 4096
        if disco_gb >= 6:
            return 8192
        return None

    SWAP_PERIGO_GB = 6.0
    # Porta do modelo grande (Talos, 22/12/2026 18:02): o 14b entrou com 5 GB de swap e 7 GB livres, o swap subiu 2 GB e o
    # Mac ficou minutos sem responder. Metade do que falta de memória livre vira swap (medido em 72 cargas do dia).
    PORTA_SWAP_GB, PORTA_SWAP_ESPEROU_GB, PORTA_ESPERA_S = 7.0, 7.5, 600.0

    def _cabe_apertado(self, e: dict, precisa: float, esperou_s: float = 0.0) -> bool:
        """Carregar sem a folga toda: metade basta. Modelo grande só entra se o swap PREVISTO ficar abaixo do limite
        e a subida prevista de swap não disparar o freio do Talos (< 2 GB); depois de 10 min esperando o teto sobe um
        pouco, mas nunca passa do teto em que o Talos corta."""
        if e["nivel"] >= macmem.AVISO or e["livre_gb"] < precisa * 0.5:
            return False
        if precisa <= self.GRANDE_GB:
            return True
        delta = max(0.0, precisa - e["livre_gb"]) * 0.5
        if delta >= 2.0:
            return False
        previsto = float(e.get("swap_gb") or 0.0) + delta
        return previsto < (self.PORTA_SWAP_ESPEROU_GB if esperou_s >= self.PORTA_ESPERA_S else self.PORTA_SWAP_GB)

    @staticmethod
    def _esperou_memoria(t: Task) -> float:
        return time.time() - t.mem_wait_start if t.mem_wait_start else 0.0

    def _guardar_memoria(self, t: Task, model: str) -> None:
        """Antes de carregar um modelo: se não cabe na RAM, ejeta LRU (sem reserva, >5 min ocioso),
        bloqueia a tarefa na fila (status=queued, blocked_reason=waiting_memory) se houver reservas ativas,
        só recusa 429 se reservas_ativas_gb + precisa_gb > RAM total."""
        if t.kind != "transcribe":
            opts0 = t.payload.get("options") if isinstance(t.payload.get("options"), dict) else None
            disco0 = next((m["size_gb"] for m in self.installed_models() if m["name"] == model), 0.0)
            teto = self.teto_ctx(disco0)
            if opts0 is not None and teto and int(opts0.get("num_ctx") or 0) > teto:
                n_imgs0 = int(t.meta.get("imagens") or _contar_imagens(t.payload))
                need = tokens_precisos(int(t.meta.get("prompt_chars") or 0), opts0.get("num_predict"), model, imagens=n_imgs0)
                alvo = teto if need <= teto else next((s_ for s_ in NUM_CTX_STEPS if s_ >= need), need)
                if alvo > TETO_GRANDE_MAX:
                    raise PedidoGrandeDemais(
                        f"pedido de ~{need} tokens não cabe em '{model}' na GPU (máximo {TETO_GRANDE_MAX} para modelo "
                        f"grande); encurte o texto ou use um modelo menor")
                opts0["num_ctx"] = min(int(opts0["num_ctx"]), alvo)
                t.meta["num_ctx"] = opts0["num_ctx"]
                t.meta["memoria"] = f"num_ctx {opts0['num_ctx']} (modelo grande, para caber na GPU)"
        carregados = self.loaded_models()
        if any(m["name"] == model for m in carregados) and not self._reservas_ativas():
            return
        if t.kind == "transcribe":
            precisa = 2.5   # Whisper large (MLX)
        else:
            disco = next((m["size_gb"] for m in self.installed_models() if m["name"] == model), 0.0)
            precisa = disco * 1.2 + 0.5  # pesos + KV cache + folga
        if self._reservas_ativas():
            self._esperar_reserva(t, model, precisa)
            return
        # respiro: logo depois de um render/lip-sync a memória ainda está voltando para o macOS
        while time.time() < self._respiro_ate:
            ok, e = macmem.cabe(precisa)
            if ok and e["nivel"] < macmem.AVISO:
                break
            t.meta["memoria"] = "respiro depois da reserva"
            time.sleep(2)
        opts = t.payload.get("options") if isinstance(t.payload.get("options"), dict) else None
        e = macmem.estado(max_age_s=0)
        if opts and e["nivel"] >= macmem.AVISO and int(opts.get("num_ctx") or 0) > 8192:
            opts["num_ctx"] = 8192
            t.meta["num_ctx"] = 8192
            t.meta["memoria"] = "num_ctx reduzido (pressão de memória)"
        ok, e = macmem.cabe(precisa, sum(m["size_vram_gb"] for m in carregados))
        # Usa mesma lógica do wait loop: ok OU (pressão < AVISO e espaço suficiente)
        if ok or self._cabe_apertado(e, precisa, self._esperou_memoria(t)):
            return
        # 1) Tenta ejetar modelos ociosos (LRU, sem reserva, >5 min)
        if carregados:
            self.evict_all(only_mine=not self.exclusive_ollama)
        # 2) Ejeção direcionada LRU
        ejetaveis = self.modelos_ejetaveis()
        for m in ejetaveis:
            ok, e = macmem.cabe(precisa)
            if ok or self._cabe_apertado(e, precisa, self._esperou_memoria(t)):
                return
            self.evict(m["modelo"])
            t.meta["memoria"] = f"ejetado LRU {m['modelo']} ({m['gb']:.1f} GB)"
            time.sleep(1)
        # 3) Verifica se cabe após ejeções
        ok, e = macmem.cabe(precisa)
        if ok or self._cabe_apertado(e, precisa, self._esperou_memoria(t)):
            return
        # 4) Se há reservas ativas (mem_lease), bloqueia a tarefa na fila em vez de falhar
        reservas_gb = sum(r["gb"] for r in self._reservas_ativas())
        mem_estado = macmem.estado()
        total_gb = mem_estado.get("total_gb", 16.0)  # fallback para Mac de 16 GB
        if reservas_gb + precisa > total_gb:
            audit.record("ai", "denied_memory_total", app=t.app, target=model, ref=t.task_id, status="denied",
                         error=f"reservas {reservas_gb:.1f} GB + modelo {precisa:.1f} GB > total {total_gb:.1f} GB")
            raise MemoriaInsuficienteTotal(reservas_gb, precisa, total_gb)
        # 5) Bloqueia a tarefa: marca para o _loop devolver ao heap com cooldown curto antes de retestar RAM
        if not t.blocked_reason:  # evita loop se já foi bloqueada antes
            t.status = "queued"
            t.blocked_reason = "waiting_memory"
            if not t.mem_wait_start:
                t.mem_wait_start = time.time()
            t.meta["mem_retry_at"] = time.time() + 8.0
            t.meta["precisa_gb"] = round(precisa, 2)
            t.meta["memoria"] = "bloqueado esperando memória"
            # Não faz heappush aqui: o _loop fará isso após detectar blocked_reason
            return
        # Se já estava bloqueada e ainda não couber, espera mais um ciclo
        fim = time.time() + self.GUARDA_ESPERA_S
        while True:
            ok, e = macmem.cabe(precisa)
            if ok or self._cabe_apertado(e, precisa, self._esperou_memoria(t)):
                return
            if time.time() > fim:
                break
            time.sleep(5)
        # aviso (não crítico) e cabe pelo menos boa parte: carrega com contexto mínimo
        # Nunca burla a trava de swap >= 4.5 GB para modelos > 5 GB (evita travar o Mac de 16 GB em swap)
        swap_atual = float(e.get("swap_gb") or 0.0)
        if e["nivel"] < macmem.CRITICO and e["livre_gb"] >= precisa * 0.6 and not (swap_atual >= 4.5 and precisa > 5.0):
            if opts is not None:
                n_imgs1 = int(t.meta.get("imagens") or _contar_imagens(t.payload))
                need_min = tokens_precisos(int(t.meta.get("prompt_chars") or 0), opts.get("num_predict"), model, imagens=n_imgs1)
                piso_ctx = 8192 if need_min > 4096 else 4096
                opts["num_ctx"] = min(int(opts.get("num_ctx") or piso_ctx), piso_ctx)
                t.meta["num_ctx"] = opts["num_ctx"]
            t.meta["memoria"] = f"carregado sob aviso com num_ctx {opts['num_ctx'] if opts is not None else 4096}"
            return
        audit.record("ai", "denied_memory", app=t.app, target=model, ref=t.task_id, status="denied",
                     error=f"livre {e['livre_gb']} GB, precisa ~{precisa:.1f} GB, pressão {e['nome']}")
        raise RuntimeError(f"memória do Mac insuficiente para {model} (livre {e['livre_gb']} GB, "
                           f"precisa ~{precisa:.1f} GB, pressão {e['nome']}); tente de novo mais tarde")

    def _esperar_reserva(self, t: Task, model: str, precisa: float) -> None:
        """Alguém reservou a memória (render pesado): só carrega o que cabe de verdade; senão espera a reserva acabar."""
        t.meta["memoria"] = "esperando reserva de memória"
        while self._reservas_ativas():
            ok, e = macmem.cabe(precisa)
            if ok and e["nivel"] < macmem.AVISO:
                t.meta["memoria"] = "carregado durante reserva (cabia)"
                return
            if t.status == "cancelled":
                raise RuntimeError("cancelada")
            time.sleep(3)
        t.meta["memoria"] = "carregado após a reserva"

    def modelos_ejetaveis(self) -> list[dict]:
        """Lista modelos carregados no Ollama que podem ser ejetados (LRU):
        - sem reserva ativa em modelo_reservas (ttl_s > agora)
        - último uso na fila há > MODELO_OCIOSO_MIN (5 min)
        - não é modelo core protegido
        - não é o modelo da tarefa ativa (_active)
        - não tem tarefa na fila (_heap) com o mesmo modelo
        Retorna lista ordenada por ultimo_uso crescente (mais antigo primeiro = mais elegível)."""
        agora = time.time()
        carregados = self.loaded_models()
        if not carregados:
            return []

        # Modelos com reserva ativa (ttl_s > agora)
        reservas_ativas = db.query(
            "SELECT model, ate FROM modelo_reservas WHERE fim IS NULL AND ate > ?", (agora,)
        )
        modelos_com_reserva = set()
        for r in reservas_ativas:
            modelos_com_reserva.add(r["model"])
            modelos_com_reserva.add(r["model"].split(":latest")[0])

        # Último uso de cada modelo na fila (tarefa ativa + heap)
        ultimo_uso: dict[str, float] = {}
        with self._lock:
            # Tarefa ativa
            if self._active:
                m = self._active.model
                base = m.split(":")[0]
                ultimo_uso[m] = max(ultimo_uso.get(m, 0), self._active.started_at or agora)
                ultimo_uso[base] = max(ultimo_uso.get(base, 0), self._active.started_at or agora)
            # Heap (fila)
            for t in self._heap:
                if t.status == "queued":
                    m = t.model
                    base = m.split(":")[0]
                    ultimo_uso[m] = max(ultimo_uso.get(m, 0), t.created_at)
                    ultimo_uso[base] = max(ultimo_uso.get(base, 0), t.created_at)

        ejetaveis = []
        for m in carregados:
            nome = m.get("name", "")
            if not nome:
                continue
            base = nome.split(":")[0]

            # Protegidos: core, com reserva ativa, tarefa ativa, na fila
            if nome in PROTECTED_CORE_MODELS or base in PROTECTED_CORE_MODELS:
                continue
            if nome in modelos_com_reserva or base in modelos_com_reserva:
                continue
            if self._active and self._active.model.split(":")[0] == base:
                continue
            if any(t.status == "queued" and t.model.split(":")[0] == base for t in self._heap):
                continue

            # Último uso
            lu = max(ultimo_uso.get(nome, 0), ultimo_uso.get(base, 0), m.get("expires_at") or 0)
            if lu == 0:
                lu = agora  # fallback: considera como uso recente

            if agora - lu < MODELO_OCIOSO_MIN:
                continue  # usado há menos de 5 min

            ejetaveis.append({
                "modelo": nome,
                "gb": float(m.get("size_vram_gb") or 0),
                "ultimo_uso": lu,
                "sem_reserva": True,
            })

        # Ordena por último uso crescente (mais antigo primeiro = LRU)
        ejetaveis.sort(key=lambda x: x["ultimo_uso"])
        return ejetaveis

    def ocupada_local(self) -> bool:
        """Há tarefa rodando no Mac agora (nuvem não conta: não ocupa a RAM daqui)."""
        with self._lock:
            t = self._active
        return t is not None and not nvidia_api.eh_remoto(t.model)

    def aliviar_memoria(self) -> int:
        """Pressão alta e fila ociosa: tira modelos da RAM."""
        with self._lock:
            ocupado = self._active is not None
        return 0 if ocupado else self.evict_all(only_mine=not self.exclusive_ollama)

    def _after(self, t: Task, model: str):
        action = "mantido"
        try:
            if nvidia_api.eh_remoto(model):
                t.meta["lifecycle_action"] = "nuvem (NVIDIA): nada a ejetar"
                return
            if t.kind == "transcribe":
                t.meta["lifecycle_action"] = "whisper (fora do Ollama)"
                return
            alta = macmem.ativo() and macmem.estado()["nivel"] >= macmem.AVISO and not any(q.status == "queued" for q in self._heap)
            # nenhum modelo fica na memória depois de usado, nem o de embedding (Felipe, 03/12/2026); só fica se a
            # PRÓXIMA tarefa da fila já é dele (não descarrega e recarrega o mesmo modelo à toa)
            proximo_igual = any(q.status == "queued" and q.model == t.model for q in self._heap)
            if (self.evict_after_task and not proximo_igual) or alta:
                carregados_nomes = {m.get("name") for m in self.loaded_models()} if t.status == "failed" else None
                precisa_ejetar = carregados_nomes is None or model in carregados_nomes or f"{model}:latest" in carregados_nomes
                if precisa_ejetar:
                    if alta:
                        action = "ejetado (pressão de memória)"
                    elif action == "mantido":
                        action = "ejetado"
                    if self.evict(model):
                        self._mine.discard(model)
                else:
                    action = "nao carregado (falhou antes)"
            elif proximo_igual:
                action = "mantido (a próxima tarefa usa o mesmo modelo)"
            if macmem.ativo():
                from . import talos_calor
                temp_now = talos_calor.temp_recente()
                if temp_now is not None and temp_now >= self.TEMP_RESPIRO_C:
                    self._respiro_ate = max(self._respiro_ate, time.time() + self.RESPIRO_CALOR_S)
                    t.meta["respiro_termico_s"] = int(self.RESPIRO_CALOR_S)
            if t.auto_lifecycle:
                prot_a, why_a = self.is_protected(model, exclude_task=t.task_id)
                if not prot_a and t.app:
                    outra_a = self.usado_por_outra_app(model, t.app)
                    prot_a, why_a = bool(outra_a), outra_a or ""
                if prot_a:
                    action = f"protegido ({why_a})"
                else:
                    ok, why = self.delete_model(model, exclude_task=t.task_id, app=t.app)
                    action = "baixado, usado e apagado" if ok else f"protegido ({why})"
            elif not proximo_igual and t.kind != "transcribe":
                from . import disco
                # menos de 150 GB livres: o de garimpo/teste usou, sai do disco; produção e reservado ficam (03/12/2026)
                if disco.pode_apagar_depois_de_usar(model, self):
                    prot_p, why_p = self.is_protected(model, exclude_task=t.task_id)
                    if prot_p and not str(why_p).startswith("pin de"):
                        action = f"{action}; fica no disco ({why_p})"
                    else:
                        ok, why = self.delete_model(model, exclude_task=t.task_id, forcar=True)
                        action = (f"{action}; apagado do disco" if ok else f"{action}; fica no disco ({why})")
        except Exception as e:  # noqa: BLE001
            action = f"aviso ({e})"
        t.meta["lifecycle_action"] = action

    def _persist(self, t: Task):
        dur = round(t.finished_at - t.started_at, 3) if t.finished_at and t.started_at else None
        db.execute("UPDATE ai_tasks SET status=?, error=?, started_at=?, finished_at=?, duration_s=?, eval_count=?,"
                   " prompt_eval_count=? WHERE task_id=?",
                   (t.status, t.error, t.started_at, t.finished_at, dur, t.meta.get("eval_count"),
                    t.meta.get("prompt_eval_count"), t.task_id))
        if t.status == "completed" and t.result is not None:
            res = t.result
            if isinstance(res, dict):
                res = {k: v for k, v in res.items() if k != "context"}   # 'context' são só tokens internos do Ollama
            db.execute("UPDATE ai_task_io SET result=?, meta=? WHERE task_id=?",
                       (json.dumps(res, ensure_ascii=False, default=str),
                        json.dumps(t.meta, ensure_ascii=False, default=str), t.task_id))
        if isinstance(t.payload, dict) and t.payload.get("images") and t.status in ("completed", "failed", "cancelled"):
            slim = {**t.payload, "images": [f"<{len(t.payload['images'])} imagem(ns) removida(s)>"]}
            db.execute("UPDATE ai_task_io SET payload=? WHERE task_id=?",
                       (json.dumps(slim, ensure_ascii=False, default=str), t.task_id))

    def _gc(self):
        cutoff = time.time() - RESULT_TTL_S
        with self._lock:
            for k in [k for k, t in self._tasks.items() if t.finished_at and t.finished_at < cutoff]:
                self._tasks.pop(k, None)

    # ---------- consulta ----------
    def get(self, task_id: str) -> Optional[Task]:
        with self._lock:
            return self._tasks.get(task_id)

    def status(self) -> dict:
        with self._lock:
            queue = [t.public() for t in sorted(self._heap) if t.status == "queued"]
            active = self._active.public() if self._active else None
            stuck = bool(active) and time.time() - self._last_progress > 600
            expressas = [t.public() for t in self._tasks.values() if t.meta.get("expresso") and t.status in ("queued", "running")]
        by_app: dict[str, int] = {}
        for q in queue:
            by_app[q["app"]] = by_app.get(q["app"], 0) + 1
        return {
            "paused": self._paused, "vram_frozen": self._frozen, "held": self._held(),
            "reservas_memoria": [{k: v for k, v in r.items() if k != "ate"} | {"restam_s": int(r["ate"] - time.time())}
                                 for r in self._reservas_ativas()],
            "ollama_closed_by_pause": self._ollama_closed, "ollama_online": self.ollama_up(),
            "active": active, "expressas": expressas, "waiting": len(queue), "waiting_by_app": by_app, "queue": queue,
            "stuck": stuck, "category_priorities": dict(self.category_priorities),
            "last_model": self._last_model, "evict_after_task": self.evict_after_task,
            "memoria": macmem.estado(),
            "baixando": dict(getattr(self, "_baixando", None) or {}) or None,
            "baixando_todos": [dict(p) for p in list(self.__dict__.get("_baixando_todos", {}).values())],
        }

    def mem_estado(self) -> dict:
        """Métrica de memória para monitoramento: livre, reservado, modelos carregados, fila bloqueada."""
        with self._lock:
            mem = macmem.estado(max_age_s=0)
            livre_gb = mem["livre_gb"]
            total_gb = mem["total_gb"]
            reservado_gb = sum(r["gb"] for r in self._reservas_ativas())
            carregados = self.loaded_models()
            # Para cada modelo carregado, verifica se há reserva ativa (mem_lease) para ele
            modelos_carregados = []
            for m in carregados:
                nome = m.get("name", "")
                if not nome:
                    continue
                base = nome.split(":")[0]
                reserva_id = None
                for rid, r in self._reservas.items():
                    # A reserva de memória (mem_lease) não é por modelo específico, mas podemos associar
                    # se o modelo é o que está sendo "protegido" indiretamente
                    pass
                # Último uso: max de tarefa ativa, heap, _last_model
                ultimo_uso = 0.0
                if self._active and self._active.model.split(":")[0] == base:
                    ultimo_uso = self._active.started_at or 0
                for t in self._heap:
                    if t.status == "queued" and t.model.split(":")[0] == base:
                        ultimo_uso = max(ultimo_uso, t.created_at)
                if self._last_model and self._last_model.split(":")[0] == base:
                    # não temos timestamp exato do _last_model, usa created_at da task mais recente no banco
                    pass
                modelos_carregados.append({
                    "modelo": nome,
                    "gb": float(m.get("size_vram_gb") or 0),
                    "reserva_id": reserva_id,
                    "ultimo_uso": ultimo_uso,
                })
            fila_bloqueada = sum(1 for t in self._heap if getattr(t, "blocked_reason", None) == "waiting_memory")
        return {
            "livre_gb": round(livre_gb, 2),
            "reservado_gb": round(reservado_gb, 2),
            "total_gb": round(total_gb, 1),
            "modelos_carregados": modelos_carregados,
            "fila_bloqueada": fila_bloqueada,
        }

    def history(self, limit: int = 50, app: Optional[str] = None) -> list[dict]:
        if app:
            return db.query("SELECT * FROM ai_tasks WHERE app=? ORDER BY created_at DESC LIMIT ?", (app, limit))
        return db.query("SELECT * FROM ai_tasks ORDER BY created_at DESC LIMIT ?", (limit,))

    def metrics(self, since_s: float = 86400) -> dict:
        since = time.time() - since_s
        ok_ = "SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END)"
        falha = "SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END)"
        by_model = db.query(
            f"SELECT model, COUNT(*) n, {ok_} ok, {falha} failed, "
            "ROUND(CAST(AVG(duration_s) AS NUMERIC),2) avg_s, SUM(eval_count) out_tokens FROM ai_tasks "
            "WHERE created_at>=? GROUP BY model ORDER BY n DESC", (since,))
        by_app = db.query(
            f"SELECT app, COUNT(*) n, {ok_} ok, ROUND(CAST(SUM(duration_s) AS NUMERIC),1) busy_s "
            "FROM ai_tasks WHERE created_at>=? GROUP BY app ORDER BY n DESC", (since,))
        ext = db.query(
            "SELECT app, provider, model, COUNT(*) n, SUM(input_tokens) in_tok, SUM(output_tokens) out_tok, "
            "ROUND(CAST(SUM(cost_usd) AS NUMERIC),4) cost FROM ai_usage WHERE ts>=? GROUP BY app, provider, model",
            (since,))
        return {"by_model": by_model, "by_app": by_app, "external": ext}

    # ---------- provedores externos ----------
    def permit(self, app: dict, provider: str, model: str, reason: str = "") -> dict:
        self._check(app, model, provider)
        pid = f"permit_{uuid.uuid4().hex[:12]}"
        db.execute("INSERT INTO ai_usage(ts,app,provider,model,permit_id,status) VALUES(?,?,?,?,?,?)",
                   (time.time(), app["name"], provider, model, pid, "permitted"))
        audit.record("ai", "external_permit", app=app["name"], target=f"{provider}:{model}", ref=pid)
        return {"ok": True, "permit_id": pid}

    def usage(self, app: dict, permit_id: str, input_tokens: int = 0, output_tokens: int = 0,
              cost_usd: float = 0.0, status: str = "ok") -> bool:
        cur = db.execute("UPDATE ai_usage SET input_tokens=?, output_tokens=?, cost_usd=?, status=? "
                         "WHERE permit_id=? AND app=?",
                         (input_tokens, output_tokens, cost_usd, status, permit_id, app["name"]))
        audit.record("ai", "external_usage", app=app["name"], ref=permit_id, status=status)
        return cur.rowcount == 1


_queue: Optional[AIQueue] = None


def get_queue() -> AIQueue:
    global _queue
    if _queue is None:
        _queue = AIQueue()
    return _queue
