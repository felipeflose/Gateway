"""Modelos da NVIDIA dentro da FILA do Gateway (Felipe, 18 e 19/12/2026).

A fila trata um modelo `nvidia/<id da NVIDIA>` pela pista expressa (ai_queue._submit_expresso): grava, audita e
manda falha ao Tártaro como as outras tarefas, com prioridade 0 e sem esperar a vez, porque não usa memória nem
modelo do Mac. Por enquanto só o Hércules e o Asclépio pedem (e o Prometeu, para provar): gateway/forja_nvidia.py.
Aqui fica só a chamada à API (com ferramentas, para o agente do Hércules).

A chave fica no .env do Gateway (NVIDIA_API_KEY, copiada do opencode em 18/12). Aqui ela só vai no cabeçalho da chamada.
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutTimeout
from typing import Any

import httpx

from . import config, db

PREFIXO = "nvidia/"
URL = "https://integrate.api.nvidia.com/v1/chat/completions"
ARMA = PREFIXO + "moonshotai/kimi-k3.1-pro"          # medido em 18/12: JSON certo em ~26 s
MAX_DIA = int(config.env("NVIDIA_MAX_DIA", "300") or 300)


_CHAMADAS = ThreadPoolExecutor(max_workers=8, thread_name_prefix="nvidia-chamada")


class NvidiaApiErro(RuntimeError):
    pass


def eh_remoto(model: str | None) -> bool:
    """Modelo de fora do Mac: NVIDIA ou API paga (modelos_api). Nada a baixar, ejetar nem reservar."""
    return str(model or "").startswith((PREFIXO, "api/"))


def chave() -> str:
    return (config.env("NVIDIA_API_KEY", "") or "").strip()


def disponivel() -> bool:
    return bool(chave())


def usadas_hoje(agora: float | None = None) -> int:
    r = db.one("SELECT COUNT(*) n FROM ai_tasks WHERE model LIKE ? AND created_at>?",
               (PREFIXO + "%", (agora or time.time()) - 86400)) or {}
    return int(r.get("n") or 0)


def pode_usar(agora: float | None = None) -> tuple[bool, str]:
    if not disponivel():
        return False, "sem NVIDIA_API_KEY no .env"
    n = usadas_hoje(agora)
    if n >= MAX_DIA:
        return False, f"teto do dia ({n}/{MAX_DIA} chamadas)"
    return True, f"{n}/{MAX_DIA} chamadas hoje"


def _mensagens(kind: str, payload: dict) -> list[dict]:
    if kind == "chat":
        msgs = []
        for m in payload.get("messages") or []:
            x = {"role": m.get("role", "user"), "content": str(m.get("content") or "")}
            x.update({k: m[k] for k in ("tool_calls", "tool_call_id") if m.get(k)})   # o agente do Hércules
            msgs.append(x)
    else:
        msgs = []
        if payload.get("system"):
            msgs.append({"role": "system", "content": str(payload["system"])})
        msgs.append({"role": "user", "content": str(payload.get("prompt") or "")})
    if payload.get("format"):                         # Ollama: format="json" ou um schema
        fmt = payload["format"]
        regra = "Responda SÓ com JSON válido, sem texto antes ou depois."
        if isinstance(fmt, dict):
            regra += " Siga este JSON Schema: " + json.dumps(fmt, ensure_ascii=False)
        msgs.insert(0, {"role": "system", "content": regra})
    return msgs


def executar(kind: str, model: str, payload: dict, *, timeout_s: float = 300.0, http: Any = None) -> dict:
    """Roda um pedido no formato do Ollama (generate/chat) na NVIDIA e devolve no formato do Ollama."""
    if kind not in ("generate", "chat"):
        raise NvidiaApiErro(f"a arma da NVIDIA não faz '{kind}' (só texto: generate/chat)")
    if not disponivel():
        raise NvidiaApiErro("sem NVIDIA_API_KEY no .env do Gateway")
    opts = payload.get("options") if isinstance(payload.get("options"), dict) else {}
    pedir = int(opts.get("num_predict") or 1200)
    body = {"model": model[len(PREFIXO):], "messages": _mensagens(kind, payload),
            "max_tokens": max(2048, pedir * 2),          # o modelo pensa antes de responder: o pensamento conta
            "temperature": float(opts.get("temperature", 0.2))}
    if payload.get("tools"):
        body["tools"] = payload["tools"]
    cli = http or httpx
    prazo = float(opts.get("timeout_s") or timeout_s)
    # Prazo de verdade (19/12/2026): o timeout do httpx vale entre um pedaço e outro da resposta, e a NVIDIA chegou a
    # prender uma chamada por 20 min. A chamada roda à parte; passou do prazo, a tarefa falha e a fila segue.
    fut = _CHAMADAS.submit(cli.post, URL, json=body, timeout=prazo,
                           headers={"Authorization": f"Bearer {chave()}", "Content-Type": "application/json"})
    try:
        r = fut.result(timeout=prazo)
    except FutTimeout as e:
        raise NvidiaApiErro(f"NVIDIA não respondeu em {int(prazo)} s (prazo)") from e
    except Exception as e:
        raise NvidiaApiErro(f"NVIDIA fora do ar: {str(e)[:200]}") from e
    if r.status_code != 200:
        raise NvidiaApiErro(f"NVIDIA HTTP {r.status_code}: {r.text[:300]}")
    d = r.json()
    ch = (d.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    texto = str(msg.get("content") or "").strip()
    pedidos = msg.get("tool_calls") or []
    if not texto and not pedidos:
        raise NvidiaApiErro(f"NVIDIA respondeu vazio (fim: {ch.get('finish_reason')})")
    uso = d.get("usage") or {}
    base = {"model": model, "done": True, "done_reason": ch.get("finish_reason") or "stop",
            "eval_count": uso.get("completion_tokens"), "prompt_eval_count": uso.get("prompt_tokens")}
    if kind == "chat":
        return {**base, "message": {"role": "assistant", "content": texto, **({"tool_calls": pedidos} if pedidos else {})}}
    return {**base, "response": texto}
