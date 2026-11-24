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

log = logging.getLogger("gateway.ai")

MAX_ALLOWED_MODEL_SIZE_GB = 12.0
MIN_FREE_DISK_GB = 15.0
NUM_CTX_STEPS = (2048, 4096, 8192, 16384)
CHARS_PER_TOKEN = 3.0
CHARS_PER_TOKEN_FAMILY = {"gemma": 4.0}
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
PROTECTED_CORE_MODELS = {"qwen2.5:0.5b", "nomic-embed-text:latest", "nomic-embed-text"}
RESULT_TTL_S = 3600

_ctx_max_cache: dict[str, int] = {}


def _chars_per_token(model: str) -> float:
    m = (model or "").lower()
    return next((r for fam, r in CHARS_PER_TOKEN_FAMILY.items() if m.startswith(fam)), CHARS_PER_TOKEN)


def fit_num_ctx(prompt: str, num_ctx: int, num_predict: Optional[int], model: str = "",
                ctx_max: Optional[int] = None) -> int:
    """Menor degrau >= pedido onde cabem prompt + resposta + folga. Nunca diminui o pedido."""
    out = int(num_predict) if num_predict else EXPECTED_OUTPUT
    need = int(len(prompt or "") / _chars_per_token(model)) + out + 256
    if need <= num_ctx:
        return num_ctx
    chosen = next((s for s in NUM_CTX_STEPS if s >= need and s >= num_ctx), max(num_ctx, NUM_CTX_STEPS[-1]))
    if ctx_max:
        chosen = max(num_ctx, min(chosen, int(ctx_max)))
    return chosen


def is_heavy(model: str) -> bool:
    m = (model or "").lower()
    return m in DISALLOWED_HEAVY_MODELS or any(h in m for h in HEAVY_HINTS)


class QueueDenied(PermissionError):
    pass


@dataclass(order=True)
class Task:
    priority: int
    seq: int
    task_id: str = field(compare=False)
    app: str = field(compare=False)
    category: str = field(compare=False)
    title: str = field(compare=False)
    model: str = field(compare=False)
    kind: str = field(compare=False)                 # generate | chat | embed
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

    def public(self) -> dict:
        return {
            "task_id": self.task_id, "app": self.app, "category": self.category, "title": self.title,
            "model": self.model, "kind": self.kind, "priority": self.priority, "status": self.status,
            "created_at": self.created_at, "started_at": self.started_at, "finished_at": self.finished_at,
            "duration_s": round((self.finished_at or time.time()) - self.started_at, 2) if self.started_at else 0,
            "error": self.error, "queued_while_held": self.queued_while_held,
            "has_result": self.result is not None, **{k: v for k, v in self.meta.items() if k in (
                "eval_count", "prompt_eval_count", "lifecycle_action", "num_ctx", "caller")},
        }


class AIQueue:
    def __init__(self, ollama_url: str = config.OLLAMA_URL, start_worker: bool = True):
        self.ollama_url = ollama_url
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._heap: list[Task] = []
        self._tasks: dict[str, Task] = {}
        self._seq = 0
        self._active: Optional[Task] = None
        self._paused = False
        self._frozen = False
        self._ollama_closed = False
        self._last_model: Optional[str] = None
        self._last_progress = time.time()
        self._http = httpx.Client(timeout=httpx.Timeout(360.0, connect=5.0))
        self.category_priorities: dict[str, int] = db.kv_get("ai_category_priorities", {}) or {}
        self.evict_after_task: bool = bool(db.kv_get("ai_evict_after_task", True))
        # Enquanto outra fila (a antiga do Falador) também usa o Ollama, o gateway só ejeta o que ele carregou.
        # Depois da virada (gateway dono exclusivo), troca de modelo libera tudo, como a fila do Falador fazia.
        self.exclusive_ollama: bool = bool(db.kv_get("ai_exclusive_ollama", False))
        self._mine: set[str] = set()
        self._worker = None
        if start_worker:
            self._start_worker()

    # ---------- infraestrutura ----------
    def _start_worker(self):
        self._worker = threading.Thread(target=self._loop, daemon=True, name="gateway-ai-worker")
        self._worker.start()

    def _ensure_worker(self):
        if self._worker is not None and not self._worker.is_alive():
            log.warning("worker da fila morto; reiniciando")
            self._start_worker()

    def _held(self) -> bool:
        return self._paused or self._frozen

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

    # ---------- enfileirar ----------
    def submit(self, app: dict, *, kind: str, model: str, payload: dict, category: Optional[str] = None,
               title: str = "", priority: Optional[int] = None, auto_lifecycle: bool = False,
               caller: Optional[str] = None) -> Task:
        model = (model or "").split(" ")[0].strip()
        if not model:
            raise QueueDenied("modelo obrigatório")
        self._check(app, model)
        if is_heavy(model):
            audit.record("ai", "denied_heavy_model", app=app["name"], target=model, status="denied")
            raise QueueDenied(f"modelo '{model}' excede o teto de {MAX_ALLOWED_MODEL_SIZE_GB} GB do Mac")
        category = (category or app["manifest"].get("ai", {}).get("category") or app["name"]).lower()
        prio = self._priority_for(app, category, priority)
        meta: dict = {"caller": caller} if caller else {}
        if kind in ("generate", "chat"):
            opts = dict(payload.get("options") or {})
            asked = int(opts.get("num_ctx") or payload.get("num_ctx") or 4096)
            text = payload.get("prompt") or "".join(
                str(m.get("content", "")) for m in payload.get("messages") or [])
            ctx_max = self.model_context_max(model) if len(text) > 3 * asked else None
            opts["num_ctx"] = fit_num_ctx(text, asked, opts.get("num_predict"), model=model, ctx_max=ctx_max)
            opts.setdefault("num_predict", DEFAULT_NUM_PREDICT)
            payload = {**payload, "options": opts}
            payload.pop("num_ctx", None)
            meta["num_ctx"] = opts["num_ctx"]
            meta["prompt_chars"] = len(text)
        with self._lock:
            self._seq += 1
            t = Task(priority=prio, seq=self._seq, task_id=f"ai_{uuid.uuid4().hex[:12]}", app=app["name"],
                     category=category, title=(title or "")[:160], model=model, kind=kind, payload=payload,
                     auto_lifecycle=auto_lifecycle, meta=meta, queued_while_held=self._held())
            heapq.heappush(self._heap, t)
            self._tasks[t.task_id] = t
            self._cond.notify_all()
        self._ensure_worker()
        db.execute("INSERT INTO ai_tasks(task_id,app,category,title,model,kind,priority,status,created_at,prompt_chars)"
                   " VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (t.task_id, t.app, category, t.title, model, kind, prio, "queued", t.created_at,
                    meta.get("prompt_chars")))
        audit.record("ai", "queued", app=app["name"], target=model, ref=t.task_id, kind=category)
        return t

    def wait(self, task: Task, timeout: float) -> Any:
        """Espera o resultado. Tempo com a fila retida (pausa/VRAM) não conta contra o prazo."""
        remaining = float(timeout)
        while True:
            try:
                return task.future.result(timeout=1.0)
            except FutTimeout:
                if self._held() and task.status == "queued":
                    continue
                remaining -= 1.0
                if remaining <= 0:
                    raise

    # ---------- controle ----------
    def cancel(self, task_id: str, by_app: Optional[str] = None) -> bool:
        with self._lock:
            t = self._tasks.get(task_id)
            if not t or t.status != "queued" or (by_app and by_app != "admin" and t.app != by_app):
                return False
            t.status = "cancelled"
            t.error = "cancelada"
            self._heap = [x for x in self._heap if x.task_id != task_id]
            heapq.heapify(self._heap)
        if not t.future.done():
            t.future.set_exception(RuntimeError("tarefa cancelada"))
        self._persist(t)
        audit.record("ai", "cancelled", app=t.app, ref=task_id, direction="admin")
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
        with self._lock:
            self._paused = False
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
            self._cond.notify_all()
        audit.record("ai", "vram_unfrozen", direction="admin")

    def evict(self, model: str) -> bool:
        try:
            r = self._http.post(f"{self.ollama_url}/api/generate", json={"model": model, "keep_alive": 0}, timeout=10)
            return r.status_code == 200
        except Exception:
            return False

    def evict_all(self, only_mine: bool = False) -> int:
        n = 0
        for m in self.loaded_models():
            name = m["name"]
            if not name or (only_mine and name not in self._mine):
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
        for _ in range(20):
            if not self.ollama_up():
                break
            time.sleep(0.5)
        else:
            subprocess.run(["pkill", "-TERM", "-f", "Ollama.app/Contents/Resources/ollama serve"], capture_output=True)
        self._ollama_closed = not self.ollama_up()
        audit.record("ai", "ollama_closed", direction="admin", status="ok" if self._ollama_closed else "error")

    def _start_ollama(self):
        subprocess.run(["open", "-g", "-j", "-a", "Ollama"], capture_output=True, timeout=15)
        for _ in range(90):
            if self.ollama_up():
                break
            time.sleep(1)
        self._ollama_closed = False
        audit.record("ai", "ollama_opened", direction="admin", status="ok" if self.ollama_up() else "error")

    # ---------- pins e modelos ----------
    def pins(self) -> list[dict]:
        return db.query("SELECT app, model, reason, ts FROM ai_pins ORDER BY model")

    def pin(self, app: str, model: str, reason: str = "") -> None:
        db.execute("INSERT OR REPLACE INTO ai_pins(app,model,reason,ts) VALUES(?,?,?,?)", (app, model, reason, time.time()))
        audit.record("ai", "model_pinned", app=app, target=model)

    def unpin(self, app: str, model: str) -> None:
        db.execute("DELETE FROM ai_pins WHERE app=? AND model=?", (app, model))
        audit.record("ai", "model_unpinned", app=app, target=model)

    def is_protected(self, model: str, exclude_task: Optional[str] = None) -> tuple[bool, str]:
        base = model.split(":")[0]
        if model in PROTECTED_CORE_MODELS:
            return True, "modelo base protegido"
        for p in self.pins():
            if p["model"] in (model, base):
                return True, f"pin de '{p['app']}' ({p['reason'] or 'sem motivo'})"
        with self._lock:
            for t in [self._active, *self._heap]:
                if t and t.task_id != exclude_task and t.status in ("queued", "running") and \
                        t.model.split(":")[0] == base:
                    return True, f"em uso na fila ({t.task_id})"
        return False, ""

    def delete_model(self, model: str, exclude_task: Optional[str] = None) -> tuple[bool, str]:
        prot, why = self.is_protected(model, exclude_task)
        if prot:
            return False, why
        self.evict(model)
        try:
            r = self._http.request("DELETE", f"{self.ollama_url}/api/delete", json={"name": model}, timeout=30)
            ok = r.status_code == 200
        except Exception as e:
            return False, str(e)
        audit.record("ai", "model_deleted", target=model, status="ok" if ok else "error")
        return ok, "" if ok else "Ollama recusou"

    def pull(self, model: str) -> tuple[bool, str]:
        if is_heavy(model):
            return False, f"'{model}' excede o teto de {MAX_ALLOWED_MODEL_SIZE_GB} GB"
        free_gb = shutil.disk_usage("/").free / 1024 ** 3
        if free_gb < MIN_FREE_DISK_GB:
            return False, f"SSD com {free_gb:.1f} GB livres (mínimo {MIN_FREE_DISK_GB})"
        try:
            with self._http.stream("POST", f"{self.ollama_url}/api/pull", json={"name": model, "stream": True},
                                   timeout=httpx.Timeout(3600, connect=5)) as r:
                last = {}
                for line in r.iter_lines():
                    if line:
                        last = json.loads(line)
                        if last.get("error"):
                            return False, last["error"]
                ok = last.get("status") == "success"
        except Exception as e:
            return False, str(e)
        audit.record("ai", "model_pulled", target=model, status="ok" if ok else "error")
        return ok, ""

    def _ensure_model(self, t: Task) -> str:
        names = {m["name"] for m in self.installed_models()}
        if t.model in names:
            return t.model
        if f"{t.model}:latest" in names:
            return f"{t.model}:latest"
        same_base = sorted(n for n in names if n.split(":")[0] == t.model.split(":")[0])
        if ":" not in t.model and same_base:
            return same_base[0]
        ok, why = self.pull(t.model)
        if not ok:
            raise RuntimeError(f"modelo '{t.model}' não instalado e o download falhou: {why}")
        t.meta["pulled"] = True
        return t.model

    # ---------- execução ----------
    def _execute(self, t: Task, model: str) -> Any:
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
        body = {**t.payload, "model": model, "stream": False}
        r = self._http.post(f"{self.ollama_url}{endpoint}", json=body)
        if r.status_code == 400 and body.get("format"):
            err = r.text.lower()
            if any(k in err for k in ("format", "json", "grammar", "schema", "template")):
                body.pop("format")
                r = self._http.post(f"{self.ollama_url}{endpoint}", json=body)
        if r.status_code >= 400:
            try:
                msg = r.json().get("error", r.text)
            except Exception:
                msg = r.text
            raise RuntimeError(f"Ollama {r.status_code} [{model}]: {str(msg)[:300]}")
        data = r.json()
        t.meta["eval_count"] = data.get("eval_count")
        t.meta["prompt_eval_count"] = data.get("prompt_eval_count")
        return data

    def _loop(self):
        while True:
            try:
                with self._cond:
                    while self._held() or not self._heap:
                        self._cond.wait(timeout=2.0)
                    t = heapq.heappop(self._heap)
                    if t.status == "cancelled":
                        continue
                    t.status = "running"
                    t.started_at = time.time()
                    self._active = t
                db.execute("UPDATE ai_tasks SET status='running', started_at=? WHERE task_id=?", (t.started_at, t.task_id))
                model = t.model
                exc: Optional[BaseException] = None
                try:
                    if self._last_model and self._last_model != t.model:
                        self.evict_all(only_mine=not self.exclusive_ollama)
                    model = self._ensure_model(t)
                    self._last_model = model
                    self._mine.add(model)
                    t.result = self._execute(t, model)
                    t.status = "completed"
                except Exception as e:  # noqa: BLE001
                    t.status = "failed"
                    t.error = str(e)[:500]
                    exc = e
                finally:
                    t.finished_at = time.time()
                    try:
                        self._persist(t)
                        audit.record("ai", "executed" if t.status == "completed" else "failed", app=t.app,
                                     target=model, ref=t.task_id, kind=t.category, status=t.status,
                                     error=t.error, latency_ms=int((t.finished_at - t.started_at) * 1000))
                    finally:
                        # quem espera é liberado já com a tarefa gravada; ejetar/apagar modelo vem depois
                        if not t.future.done():
                            if exc is None:
                                t.future.set_result(t.result)
                            else:
                                t.future.set_exception(exc)
                    self._after(t, model)
                    with self._lock:
                        self._active = None
                        self._last_progress = time.time()
                    self._gc()
            except Exception:  # noqa: BLE001
                log.exception("erro no loop da fila")
                time.sleep(1)

    def _after(self, t: Task, model: str):
        action = "mantido"
        try:
            if self.evict_after_task and t.kind != "embed":
                if self.evict(model):
                    self._mine.discard(model)
            if t.auto_lifecycle:
                ok, why = self.delete_model(model, exclude_task=t.task_id)
                action = "baixado, usado e apagado" if ok else f"protegido ({why})"
        except Exception as e:  # noqa: BLE001
            action = f"aviso ({e})"
        t.meta["lifecycle_action"] = action

    def _persist(self, t: Task):
        dur = round(t.finished_at - t.started_at, 3) if t.finished_at and t.started_at else None
        db.execute("UPDATE ai_tasks SET status=?, error=?, started_at=?, finished_at=?, duration_s=?, eval_count=?,"
                   " prompt_eval_count=? WHERE task_id=?",
                   (t.status, t.error, t.started_at, t.finished_at, dur, t.meta.get("eval_count"),
                    t.meta.get("prompt_eval_count"), t.task_id))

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
        by_app: dict[str, int] = {}
        for q in queue:
            by_app[q["app"]] = by_app.get(q["app"], 0) + 1
        return {
            "paused": self._paused, "vram_frozen": self._frozen, "held": self._held(),
            "ollama_closed_by_pause": self._ollama_closed, "ollama_online": self.ollama_up(),
            "active": active, "waiting": len(queue), "waiting_by_app": by_app, "queue": queue,
            "stuck": stuck, "category_priorities": dict(self.category_priorities),
            "last_model": self._last_model, "evict_after_task": self.evict_after_task,
        }

    def history(self, limit: int = 50, app: Optional[str] = None) -> list[dict]:
        if app:
            return db.query("SELECT * FROM ai_tasks WHERE app=? ORDER BY created_at DESC LIMIT ?", (app, limit))
        return db.query("SELECT * FROM ai_tasks ORDER BY created_at DESC LIMIT ?", (limit,))

    def metrics(self, since_s: float = 86400) -> dict:
        since = time.time() - since_s
        by_model = db.query(
            "SELECT model, COUNT(*) n, SUM(status='completed') ok, SUM(status='failed') failed, "
            "ROUND(AVG(duration_s),2) avg_s, SUM(eval_count) out_tokens FROM ai_tasks WHERE created_at>=? "
            "GROUP BY model ORDER BY n DESC", (since,))
        by_app = db.query(
            "SELECT app, COUNT(*) n, SUM(status='completed') ok, ROUND(SUM(duration_s),1) busy_s "
            "FROM ai_tasks WHERE created_at>=? GROUP BY app ORDER BY n DESC", (since,))
        ext = db.query(
            "SELECT app, provider, model, COUNT(*) n, SUM(input_tokens) in_tok, SUM(output_tokens) out_tok, "
            "ROUND(SUM(cost_usd),4) cost FROM ai_usage WHERE ts>=? GROUP BY app, provider, model", (since,))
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
