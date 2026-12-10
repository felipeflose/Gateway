"""Ficha técnica dos modelos: fatos medidos que valem para qualquer app (cabe no Mac? responde JSON? é rápido?).

Não diz se um modelo é bom juiz ou bom roteirista: isso é prova de cargo de cada app (a Copa do Falador).
Proposta: docs/PROPOSTA_FICHA_TECNICA_MODELOS.md (fase 1).

A bateria roda PELA PRÓPRIA FILA (categoria `ficha_tecnica`, ação `fazer_prova`, prioridade 5), uma chamada por
tarefa, então qualquer tarefa de app passa na frente entre uma chamada e outra. Nunca baixa modelo: só mede o que
já está instalado. A nota é objetiva (o motor confere a resposta), sem LLM corrigindo LLM.
"""
from __future__ import annotations

import json
import logging
import statistics
import threading
import time
from typing import Any, Optional

from . import ai_queue, audit, db

log = logging.getLogger("gateway.cards")

BATTERY_VERSION = 1
CATEGORY = "ficha_tecnica"
PRIORITY = 5
CALL_TIMEOUT_S = 180.0      # executando (o tempo na fila não conta)
QUEUE_MAX_WAIT_S = 30 * 60  # esperando na fila: passou disso, a bateria para e o modelo fica pendente

# Limites da aptidão (perguntas em aberto da proposta; valores sugeridos)
JSON_OK_MIN = 0.9
P95_MAX_S = 20.0
RAM_MAX_GB = ai_queue.MAX_ALLOWED_MODEL_SIZE_GB

GATEWAY_APP = {"name": "gateway", "status": "active", "admin": True, "manifest": {}}

ACOES = ["pular", "abaixar", "nada"]
SCHEMA = {"type": "object", "properties": {"acao": {"type": "string", "enum": ACOES}}, "required": ["acao"]}
SYSTEM = (
    "Você controla um dinossauro num jogo de corrida. A cada pergunta, escolha UMA ação.\n"
    "Regras:\n"
    "- Se o obstáculo está a mais de 12 frames de colidir: nada.\n"
    "- Cacto a 12 frames ou menos: pular.\n"
    "- Pássaro baixo a 12 frames ou menos: pular.\n"
    "- Pássaro médio a 12 frames ou menos: abaixar.\n"
    "- Pássaro alto: nada (ele passa por cima).\n"
    "- Se o dinossauro já está no ar, não dá para pular de novo: nada.\n"
    'Responda só com JSON: {"acao": "pular" | "abaixar" | "nada"}.'
)
# (obstáculo, frames até colidir, dino no ar?) -> resposta certa
CASES: list[tuple[str, int, bool, str]] = [
    ("cacto pequeno", 8, False, "pular"),
    ("cacto grande", 40, False, "nada"),
    ("pássaro médio", 6, False, "abaixar"),
    ("pássaro alto", 5, False, "nada"),
    ("pássaro baixo", 10, False, "pular"),
    ("grupo de 3 cactos", 11, False, "pular"),
    ("cacto pequeno", 4, True, "nada"),
    ("pássaro médio", 30, False, "nada"),
    ("pássaro baixo", 3, False, "pular"),
    ("cacto grande", 12, False, "pular"),
]
REPEATS = 2   # o caso 0 roda mais 2 vezes: determinismo com temperatura 0

_lock = threading.Lock()
_running: dict[str, dict] = {}     # modelo -> progresso (só memória)


def _prompt(case: tuple[str, int, bool, str]) -> str:
    obst, frames, no_ar, _ = case
    return (f"Obstáculo à frente: {obst}. Frames até colidir: {frames}. "
            f"Dinossauro {'no ar' if no_ar else 'no chão'}. Qual a ação?")


def parse_acao(text: str) -> Optional[str]:
    """Ação válida da resposta, ou None (JSON quebrado ou fora do enum)."""
    try:
        val = json.loads((text or "").strip())
    except Exception:
        return None
    acao = val.get("acao") if isinstance(val, dict) else None
    return acao if acao in ACOES else None


def _pct(vals: list[float], p: float) -> Optional[float]:
    if not vals:
        return None
    if len(vals) == 1:
        return round(vals[0], 3)
    s = sorted(vals)
    k = (len(s) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (k - lo), 3)


def _tipo(name: str, caps: list[str]) -> str:
    low = name.lower()
    if "embedding" in caps and "completion" not in caps:
        return "embedding"
    if "vision" in caps:
        return "visao"
    if "coder" in low or "code" in low.split(":")[0]:
        return "codigo"
    return "texto"


def _installed(q: ai_queue.AIQueue) -> dict[str, dict]:
    try:
        r = q._http.get(f"{q.ollama_url}/api/tags", timeout=5)
        return {m["name"]: m for m in r.json().get("models", [])}
    except Exception:
        return {}


def _resolve(name: str, installed: dict[str, dict]) -> Optional[str]:
    name = (name or "").strip()
    if name in installed:
        return name
    if f"{name}:latest" in installed:
        return f"{name}:latest"
    return None


class _RamWatch:
    """Lê /api/ps durante a bateria e guarda o maior size_vram do modelo (a fila ejeta depois de cada tarefa)."""

    def __init__(self, q: ai_queue.AIQueue, model: str, every_s: float = 0.5):
        self.q, self.model, self.every_s = q, model, every_s
        self.max_bytes = 0
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True, name=f"ram-{model}")

    def _run(self):
        while not self._stop.is_set():
            try:
                for m in self.q._http.get(f"{self.q.ollama_url}/api/ps", timeout=2).json().get("models", []):
                    if m.get("name") == self.model or m.get("model") == self.model:
                        self.max_bytes = max(self.max_bytes, int(m.get("size_vram") or m.get("size") or 0))
            except Exception:
                pass
            self._stop.wait(self.every_s)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *_):
        self._stop.set()
        self._t.join(timeout=3)


class BatteryInterrupted(RuntimeError):
    """A fila ou o Mac não deixaram medir (espera longa, cancelada, sem memória). Não é culpa do modelo:
    a bateria para sem gravar ficha e o modelo continua pendente."""


# erros da fila/hardware, nunca do modelo
INFRA_ERRORS = ("memória do Mac insuficiente", "tarefa cancelada", "excede o teto", "Ollama fora")


def _wait(q: ai_queue.AIQueue, t: ai_queue.Task) -> Any:
    """Espera a tarefa. Tempo parado na fila (apps na frente, fila pausada) não conta contra o modelo:
    só CALL_TIMEOUT_S de execução. Se ficar mais de QUEUE_MAX_WAIT_S esperando, cancela e interrompe a bateria."""
    queued_since, ran = time.time(), 0.0
    while True:
        try:
            return t.future.result(timeout=1.0)
        except ai_queue.FutTimeout:
            if t.status == "running":
                ran += 1.0
                if ran > CALL_TIMEOUT_S:
                    raise TimeoutError(f"passou de {CALL_TIMEOUT_S:g} s executando")
            elif t.status == "queued" and time.time() - queued_since > QUEUE_MAX_WAIT_S:
                q.cancel(t.task_id)
                raise BatteryInterrupted(f"{t.model}: fila ocupada há mais de {QUEUE_MAX_WAIT_S / 60:g} min")


def _call(q: ai_queue.AIQueue, model: str, prompt: str, think: Optional[bool]) -> dict:
    """Uma chamada pela fila. Devolve {acao, latency_s, load_s, tokens_por_s, raw_ok, erro}."""
    payload: dict[str, Any] = {
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        "format": SCHEMA, "options": {"temperature": 0, "num_ctx": 2048, "num_predict": 64, "seed": 42},
    }
    if think is not None:
        payload["think"] = think
    t0 = time.time()
    # o título leva "prova": a fila deduz a ação fazer_prova (sem depender do parâmetro `acao`)
    t = q.submit(GATEWAY_APP, kind="chat", model=model, payload=payload, category=CATEGORY,
                 title=f"ficha técnica (prova de aptidão): {model}", priority=PRIORITY, caller="model_cards")
    try:
        res = _wait(q, t) or {}
    except BatteryInterrupted:
        raise
    except Exception as e:  # noqa: BLE001
        msg = str(e)[:200]
        if any(k in msg for k in INFRA_ERRORS):
            raise BatteryInterrupted(f"{model}: {msg}") from e
        return {"acao": None, "texto": None, "latency_s": round(time.time() - t0, 3), "load_s": None,
                "tokens_por_s": None, "erro": msg}
    texto = ((res.get("message") or {}).get("content") or "")
    total, load = res.get("total_duration"), res.get("load_duration")
    if total:
        lat = max(0.0, (total - (load or 0)) / 1e9)
    else:
        lat = (t.finished_at or time.time()) - (t.started_at or t0)
    ev, evd = res.get("eval_count"), res.get("eval_duration")
    return {"acao": parse_acao(texto), "texto": texto.strip()[:200], "latency_s": round(lat, 3),
            "load_s": round(load / 1e9, 3) if load else None,
            "tokens_por_s": round(ev / (evd / 1e9), 1) if ev and evd else None, "erro": None}


def _save(model: str, card: dict) -> dict:
    db.garantir_modelo(model)
    db.execute("INSERT INTO model_cards(model, card, aptidao, motivo, versao_bateria, digest, medido_em) "
               "VALUES(?,?,?,?,?,?,?) ON CONFLICT(model) DO UPDATE SET card=excluded.card, aptidao=excluded.aptidao, "
               "motivo=excluded.motivo, versao_bateria=excluded.versao_bateria, digest=excluded.digest, "
               "medido_em=excluded.medido_em",
               (model, json.dumps(card, ensure_ascii=False), card["aptidao"], card.get("motivo"),
                BATTERY_VERSION, card.get("digest"), card["medido_em"]))
    audit.record("ai", "model_card", app="gateway", target=model, kind=CATEGORY, status=card["aptidao"],
                 error=card.get("motivo"))
    return card


def measure(model: str, q: Optional[ai_queue.AIQueue] = None) -> dict:
    """Mede um modelo instalado e grava a ficha. Levanta ValueError se o modelo não estiver instalado."""
    q = q or ai_queue.get_queue()
    installed = _installed(q)
    name = _resolve(model, installed)
    if not name:
        raise ValueError(f"modelo '{model}' não está instalado (a ficha não baixa modelos)")
    info = installed[name]
    det = info.get("details") or {}
    caps = list(info.get("capabilities") or [])
    size_gb = round((info.get("size") or 0) / 1024 ** 3, 2)
    card: dict[str, Any] = {
        "model": name, "digest": info.get("digest"), "versao_bateria": BATTERY_VERSION,
        "size_gb_installed": size_gb, "family": det.get("family"), "params": det.get("parameter_size"),
        "quant": det.get("quantization_level"), "capabilities": caps, "tipo": _tipo(name, caps),
        "context_max": q.model_context_max(name), "suporta_think": "thinking" in caps,
    }
    with _lock:
        _running[name] = {"model": name, "feitas": 0, "total": len(CASES) + REPEATS, "inicio": time.time()}

    def done(aptidao: str, motivo: Optional[str]) -> dict:
        card.update({"aptidao": aptidao, "motivo": motivo, "medido_em": time.time()})
        with _lock:
            _running.pop(name, None)
        return _save(name, card)

    if card["tipo"] == "embedding":
        return done("liberado", "embedding: só vetorizar (bateria de JSON não se aplica)")
    if ai_queue.is_heavy(name) or size_gb > RAM_MAX_GB:
        return done("barrado", f"não cabe no Mac ({size_gb} GB, teto {RAM_MAX_GB} GB)")

    think = False if card["suporta_think"] else None
    calls: list[dict] = []
    try:
        with _RamWatch(q, name) as ram:
            for i, case in enumerate([*CASES, *[CASES[0]] * REPEATS]):
                c = _call(q, name, _prompt(case), think)
                c["certa"] = case[3]
                calls.append(c)
                with _lock:
                    if name in _running:
                        _running[name]["feitas"] = i + 1
    except BatteryInterrupted as e:
        with _lock:
            _running.pop(name, None)
        audit.record("ai", "model_card_interrupted", app="gateway", target=name, kind=CATEGORY, status="skipped",
                     error=str(e)[:200])
        raise
    principais = calls[:len(CASES)]
    lats = [c["latency_s"] for c in calls if c["erro"] is None]
    tps = [c["tokens_por_s"] for c in calls if c["tokens_por_s"]]
    loads = [c["load_s"] for c in calls if c["load_s"]]
    rep = [c["texto"] for c in [calls[0], *calls[len(CASES):]] if c["erro"] is None]
    ram_gb = round(ram.max_bytes / 1024 ** 3, 2) if ram.max_bytes else None
    card.update({
        "ram_gb_loaded": ram_gb,
        "json_ok_rate": round(sum(1 for c in principais if c["acao"]) / len(CASES), 3),
        "acerto_rate": round(sum(1 for c in principais if c["acao"] == c["certa"]) / len(CASES), 3),
        "determinismo": (len(set(rep)) == 1) if len(rep) == REPEATS + 1 else None,
        "latency_p50_s": _pct(lats, 0.5), "latency_p95_s": _pct(lats, 0.95),
        "tokens_por_s": round(statistics.median(tps), 1) if tps else None,
        "load_s_mediana": round(statistics.median(loads), 2) if loads else None,
        "erros": sum(1 for c in calls if c["erro"]),
        "chamadas": [{k: c[k] for k in ("acao", "certa", "latency_s", "erro")} for c in calls],
    })
    motivos = []
    if ram_gb and ram_gb > RAM_MAX_GB:
        motivos.append(f"ocupa {ram_gb} GB carregado (teto {RAM_MAX_GB} GB)")
    if card["json_ok_rate"] < JSON_OK_MIN:
        motivos.append(f"JSON válido em {card['json_ok_rate']:.0%} (mínimo {JSON_OK_MIN:.0%})")
    if card["latency_p95_s"] is None or card["latency_p95_s"] > P95_MAX_S:
        motivos.append(f"latência p95 {card['latency_p95_s']} s (máximo {P95_MAX_S:g} s)")
    return done("barrado" if motivos else "liberado", "; ".join(motivos) or None)


# ---------- consulta ----------
def _row(r: dict) -> dict:
    card = json.loads(r["card"])
    card["desatualizada"] = r["versao_bateria"] != BATTERY_VERSION
    return card


def get(model: str) -> Optional[dict]:
    r = db.one("SELECT * FROM model_cards WHERE model=? OR model=?", (model, f"{model}:latest"))
    return _row(r) if r else None


def list_cards(aptidao: Optional[str] = None, tipo: Optional[str] = None, max_ram_gb: Optional[float] = None,
               family_not: Optional[str] = None) -> list[dict]:
    out = []
    for r in db.query("SELECT * FROM model_cards ORDER BY model"):
        c = _row(r)
        if aptidao and c.get("aptidao") != aptidao:
            continue
        if tipo and c.get("tipo") != tipo:
            continue
        if max_ram_gb is not None and (c.get("ram_gb_loaded") or c.get("size_gb_installed") or 0) > max_ram_gb:
            continue
        if family_not and (c.get("family") or "") == family_not:
            continue
        out.append(c)
    return out


def pending(q: Optional[ai_queue.AIQueue] = None) -> list[str]:
    """Instalados sem ficha, com ficha de bateria antiga ou com outro digest (modelo atualizado)."""
    q = q or ai_queue.get_queue()
    cards = {r["model"]: r for r in db.query("SELECT model, versao_bateria, digest FROM model_cards")}
    out = []
    for name, info in _installed(q).items():
        r = cards.get(name)
        if not r or r["versao_bateria"] != BATTERY_VERSION or (info.get("digest") and r["digest"] != info["digest"]):
            out.append(name)
    return sorted(out)


def running() -> list[dict]:
    with _lock:
        return [dict(v) for v in _running.values()]


def measure_in_background(models: list[str], q: Optional[ai_queue.AIQueue] = None) -> list[str]:
    """Mede em sequência numa thread (um modelo por vez). Devolve os que vão ser medidos."""
    with _lock:
        todo = [m for m in models if m not in _running]

    def run():
        for m in todo:
            try:
                measure(m, q)
            except BatteryInterrupted as e:   # fila/Mac sem folga: para tudo, os modelos seguem pendentes
                log.warning("ficha interrompida: %s", e)
                break
            except Exception as e:  # noqa: BLE001
                log.warning("ficha de %s falhou: %s", m, e)
                with _lock:
                    _running.pop(m, None)

    if todo:
        threading.Thread(target=run, daemon=True, name="model-cards").start()
    return todo
