"""Arma da nuvem: modelos da NVIDIA chamados PELA FILA do Gateway (Felipe, 18/12/2026).

"Arma do Prometeu": a NVIDIA entra no arsenal como as outras armas, mas roda na nuvem. A fila trata um modelo
`nvidia/<id da NVIDIA>` como os outros (mesma ordem, prioridade, registro, Tártaro) e só pula o que é do Mac: guarda
de memória, download e ejeção. O Prometeu só entrega esta arma a quem os modelos locais estão errando, e há um teto
de chamadas por dia (NVIDIA_MAX_DIA).

A chave fica no .env do Gateway (NVIDIA_API_KEY, copiada do opencode em 18/12). Aqui ela só vai no cabeçalho da chamada.
"""
from __future__ import annotations

import json
import time
from typing import Any

import httpx

from . import config, db

PREFIXO = "nvidia/"
URL = "https://integrate.api.nvidia.com/v1/chat/completions"
ARMA = PREFIXO + "moonshotai/kimi-k3.1-pro"          # medido em 18/12: JSON certo em ~26 s
MAX_DIA = int(config.env("NVIDIA_MAX_DIA", "300") or 300)


class NvidiaApiErro(RuntimeError):
    pass


def eh_remoto(model: str | None) -> bool:
    return str(model or "").startswith(PREFIXO)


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
        msgs = [{"role": m.get("role", "user"), "content": str(m.get("content") or "")} for m in payload.get("messages") or []]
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
    cli = http or httpx
    try:
        r = cli.post(URL, json=body, timeout=timeout_s,
                     headers={"Authorization": f"Bearer {chave()}", "Content-Type": "application/json"})
    except Exception as e:
        raise NvidiaApiErro(f"NVIDIA fora do ar: {str(e)[:200]}") from e
    if r.status_code != 200:
        raise NvidiaApiErro(f"NVIDIA HTTP {r.status_code}: {r.text[:300]}")
    d = r.json()
    ch = (d.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    texto = str(msg.get("content") or "").strip()
    if not texto:
        raise NvidiaApiErro(f"NVIDIA respondeu vazio (fim: {ch.get('finish_reason')})")
    uso = d.get("usage") or {}
    base = {"model": model, "done": True, "done_reason": ch.get("finish_reason") or "stop",
            "eval_count": uso.get("completion_tokens"), "prompt_eval_count": uso.get("prompt_tokens")}
    if kind == "chat":
        return {**base, "message": {"role": "assistant", "content": texto}}
    return {**base, "response": texto}
