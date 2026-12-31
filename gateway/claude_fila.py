"""A pista de nuvem da FILA do Gateway, atendida pelo `agy` (Felipe, 30/12/2026: "o agy será o n2 de todos").

A fila trata `agy/<nome>` pela pista expressa (ai_queue._submit_expresso): grava, audita e manda falha ao Tártaro,
sem esperar a vez, porque não usa modelo do Mac. Sem ferramenta nenhuma: o texto do card é dado. O nome do módulo
e das funções é o antigo; o claude da assinatura não é mais chamado aqui.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

from . import db, hercules, macmem

PREFIXO = "agy/"
N2 = os.environ.get("GATEWAY_N2", "agy/rapido")   # um N2 só para todos, nenhum agente tem modelo próprio; vazio = sem nuvem
ANTIGO = "claude/"                 # pedido que já estava na fila quando a troca entrou
QUEM = ("odisseu", "zeus", "angelia", "homero", "tiresias")   # quem a fila deixa pedir
MAX_DIA = int(os.environ.get("CLAUDE_FILA_MAX_DIA", "600"))   # a assinatura é a mesma que o Felipe usa
DESCANSO_S = 600                   # falhou (limite da assinatura, rede): o modelo local assume por 10 min
TEMPO_S = 240
AGY_BIN = Path.home() / ".local" / "bin" / "agy"
MODELOS_AGY = ("gemini-4-carbon-medium", "gemini-4-neon-medium")   # o pool claude do agy é curto; ficou de fora


class ClaudeErro(RuntimeError):
    pass


def eh_claude(model: str | None) -> bool:
    return str(model or "").startswith((PREFIXO, ANTIGO))


def pode_usar(agora: float | None = None) -> tuple[bool, str]:
    agora = agora or time.time()
    r = db.one("SELECT COUNT(*) AS n, MAX(CASE WHEN status='failed' THEN finished_at END) AS falha FROM ai_tasks "
               "WHERE (model LIKE ? OR model LIKE ?) AND created_at>?", (PREFIXO + "%", ANTIGO + "%", agora - 86400)) or {}
    if int(r.get("n") or 0) >= MAX_DIA:
        return False, f"teto do dia ({MAX_DIA} chamadas)"
    if agora - float(r.get("falha") or 0) < DESCANSO_S:
        return False, "falhou há pouco"
    if macmem.ativo() and macmem.estado()["nivel"] >= macmem.CRITICO:
        return False, "memória do Mac crítica"
    return True, "ok"


def executar(kind: str, model: str, payload: dict) -> dict:
    """Roda um `generate` no agy, numa pasta vazia, e devolve no formato do Ollama."""
    if kind != "generate":
        raise ClaudeErro(f"a pista de nuvem só faz generate, não '{kind}'")
    if not AGY_BIN.is_file():
        raise ClaudeErro(f"agy não encontrado em {AGY_BIN}")
    erros = []
    for m in MODELOS_AGY:
        cmd = [str(AGY_BIN), f"--model={m}", f"--print={payload.get('prompt') or ''}", "--print-timeout=3m",
               "--sandbox", "--disable-slash-commands", "--output-format=json"]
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
            return {"model": model, "done": True, "response": texto, "eval_count": uso.get("output_tokens"),
                    "prompt_eval_count": uso.get("input_tokens")}
        except Exception as e:  # noqa: BLE001
            erros.append(f"{m}: {str(e)[:120]}")
    raise ClaudeErro("agy falhou: " + "; ".join(erros))
