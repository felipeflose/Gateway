"""Claude Haiku dentro da FILA do Gateway, para o 🧭 Odisseu (Felipe, 22/12/2026: "dê para ele o haiku").

A fila trata `claude/<modelo>` pela pista expressa (ai_queue._submit_expresso): grava, audita e manda falha ao
Tártaro, sem esperar a vez, porque não usa modelo do Mac. Só pela assinatura do claude.ai, nunca pela API, e sem
ferramenta nenhuma: o texto do card é dado, e o que volta passa no portão do Odisseu.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

from . import db, hercules, macmem

PREFIXO = "claude/"
QUEM = ("odisseu", "zeus", "angelia", "homero")   # quem a fila deixa pedir
MAX_DIA = int(os.environ.get("CLAUDE_FILA_MAX_DIA", "600"))   # a assinatura é a mesma que o Felipe usa
DESCANSO_S = 600                   # falhou (limite da assinatura, rede): o modelo local assume por 10 min
TEMPO_S = 240
AGY_BIN = Path.home() / ".local" / "bin" / "agy"
FALLBACK_AGY = ("claude-sonnet-5-5-low", "gemini-4-carbon-medium")


class ClaudeErro(RuntimeError):
    pass


def eh_claude(model: str | None) -> bool:
    return str(model or "").startswith(PREFIXO)


def pode_usar(agora: float | None = None) -> tuple[bool, str]:
    agora = agora or time.time()
    r = db.one("SELECT COUNT(*) AS n, MAX(CASE WHEN status='failed' THEN finished_at END) AS falha FROM ai_tasks "
               "WHERE model LIKE ? AND created_at>?", (PREFIXO + "%", agora - 86400)) or {}
    if int(r.get("n") or 0) >= MAX_DIA:
        return False, f"teto do dia ({MAX_DIA} chamadas)"
    if agora - float(r.get("falha") or 0) < DESCANSO_S:
        return False, "falhou há pouco"
    if macmem.ativo() and macmem.estado()["nivel"] >= macmem.CRITICO:
        return False, "memória do Mac crítica"
    return True, "ok"


def _executar_agy(model: str, prompt: str) -> dict:
    """Fallback automático via `agy` (sem ferramentas) quando a assinatura do claude.ai atinge o limite semanal."""
    if not AGY_BIN.is_file():
        raise ClaudeErro(f"agy não encontrado em {AGY_BIN}")
    erros = []
    for m in FALLBACK_AGY:
        cmd = [str(AGY_BIN), f"--model={m}", f"--print={prompt}", "--print-timeout=3m",
               "--disable-slash-commands", "--output-format=json"]
        try:
            with tempfile.TemporaryDirectory() as vazio:
                p = hercules._sh(cmd, cwd=vazio, timeout=TEMPO_S)
            linhas = [ln for ln in (p.stdout or "").splitlines() if ln.strip().startswith("{")]
            out = json.loads(linhas[-1])
            if out.get("is_error") or out.get("status") == "ERROR" or out.get("error"):
                raise ClaudeErro(str(out.get("error") or out.get("result") or "erro")[:200])
            txt = out.get("response") if out.get("response") is not None else out.get("result")
            texto = (json.dumps(txt, ensure_ascii=False) if isinstance(txt, dict) else str(txt or "")).strip()
            if not texto:
                raise ClaudeErro("resposta vazia")
            uso = out.get("usage") or {}
            return {
                "model": model,
                "done": True,
                "response": texto,
                "eval_count": uso.get("output_tokens"),
                "prompt_eval_count": uso.get("input_tokens"),
            }
        except Exception as e:  # noqa: BLE001
            erros.append(f"{m}: {str(e)[:120]}")
    raise ClaudeErro("agy fallback falhou: " + "; ".join(erros))


def executar(kind: str, model: str, payload: dict) -> dict:
    """Roda um `generate` no claude da assinatura (com fallback para `agy` em caso de limite) e devolve no formato do Ollama."""
    if kind != "generate":
        raise ClaudeErro(f"o Claude na fila só faz generate, não '{kind}'")
    prompt = str(payload.get("prompt") or "")
    try:
        hercules.conferir_assinatura()
        cmd = [str(hercules.CLAUDE_BIN), "-p", prompt, "--model", model[len(PREFIXO):],
               "--output-format", "json", "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence"]
        with tempfile.TemporaryDirectory() as vazio:
            p = hercules._sh(cmd, cwd=vazio, timeout=TEMPO_S, env=hercules._env_assinatura())
        try:
            out = json.loads((p.stdout or "").strip().splitlines()[-1])
        except Exception as e:
            raise ClaudeErro(f"claude não devolveu JSON (código {p.returncode}): {(p.stderr or p.stdout or '')[-300:]}") from e
        texto = str(out.get("result") or "").strip()
        if out.get("is_error") or not texto:
            raise ClaudeErro(f"claude: {texto[:300] or 'resposta vazia'}")
        uso = out.get("usage") or {}
        entrada = sum(int(uso.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        return {"model": model, "done": True, "response": texto, "eval_count": uso.get("output_tokens"), "prompt_eval_count": entrada}
    except ClaudeErro as e:
        msg = str(e).lower()
        if any(k in msg for k in ("weekly limit", "usage limit", "rate limit", "resets ")):
            try:
                return _executar_agy(model, prompt)
            except ClaudeErro:
                pass
        raise
