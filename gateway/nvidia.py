"""Modelos da NVIDIA pelo opencode do app (Felipe, 18/12/2026).

A chave da NVIDIA fica no opencode (login do app OpenCode); quem usa este módulo nunca a lê. Usado pelo 💪 Hércules
(motor principal, com ferramentas travadas na cópia de trabalho) e pelos três do ⚕️ Asclépio (motor principal, sem
ferramenta nenhuma: só lê o pedido e responde JSON).

Atenção: o `opencode` em ~/.opencode/bin é velho (1.19) e quebra com o banco do app (2.5). Use o que vem no app.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

OPENCODE_BIN = Path("/Applications/OpenCode.app/Contents/Resources/opencode-cli")
MODELO = "nvidia/moonshotai/kimi-k3.1-pro"
SEM_FERRAMENTAS = {"$schema": "https://opencode.ai/config.json", "permission": {"*": "deny"}}


class NvidiaErro(RuntimeError):
    pass


def disponivel() -> bool:
    return OPENCODE_BIN.is_file()


def _env(config: Path) -> dict:
    # sem variáveis da Anthropic: o opencode não pode trocar de provedor por causa do ambiente
    env = {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC_")}
    return {**env, "OPENCODE_CONFIG": str(config)}


def rodar(cwd: Path, prompt: str, config: dict, *, timeout_s: int = 1800, titulo: str = "gateway") -> str:
    """Roda o opencode na pasta `cwd` com as permissões de `config`. Devolve o último texto do modelo."""
    if not disponivel():
        raise NvidiaErro("opencode não instalado em /Applications/OpenCode.app")
    with tempfile.TemporaryDirectory(prefix="oc_cfg_") as d:
        cfg = Path(d) / "opencode.json"
        cfg.write_text(json.dumps(config, ensure_ascii=False))
        cmd = [str(OPENCODE_BIN), "run", "--standalone", "--archived", "--auto", "--format", "json", "-m", MODELO,
               "--title", titulo, prompt]
        try:
            p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout_s, env=_env(cfg))
        except subprocess.TimeoutExpired as e:
            raise NvidiaErro(f"NVIDIA não respondeu em {timeout_s // 60} min") from e
    textos, erros = [], []
    for ln in (p.stdout or "").splitlines():
        try:
            e = json.loads(ln)
        except Exception:
            continue
        if e.get("type") == "text":
            textos.append(str((e.get("part") or {}).get("text") or ""))
        elif e.get("type") == "error":
            erros.append(str(e.get("error") or e)[:300])
    if p.returncode != 0 or not any(t.strip() for t in textos):
        motivo = " ".join(erros) or (p.stderr or "").strip() or ("o modelo terminou sem resposta" if p.returncode == 0 else p.stdout or "")
        raise NvidiaErro(f"opencode/NVIDIA falhou (código {p.returncode}): {motivo[-400:]}")
    return [t for t in textos if t.strip()][-1]


def pedir_json(prompt: str, schema: dict, *, timeout_s: int = 600) -> dict[str, Any]:
    """Pergunta sem ferramenta nenhuma (pasta vazia, tudo negado) e devolve o JSON da resposta."""
    pedido = (prompt + "\n\nResponda SÓ com um objeto JSON, sem texto antes ou depois, seguindo este JSON Schema:\n"
              + json.dumps(schema, ensure_ascii=False))
    with tempfile.TemporaryDirectory(prefix="nv_") as vazia:
        txt = rodar(Path(vazia), pedido, SEM_FERRAMENTAS, timeout_s=timeout_s)
    m = re.search(r"\{.*\}", txt, flags=re.S)
    try:
        out = json.loads(m.group(0)) if m else None
    except Exception:
        out = None
    if not isinstance(out, dict):
        raise NvidiaErro(f"NVIDIA respondeu sem JSON: {txt[:200]}")
    falta = [k for k in schema.get("required", []) if k not in out]
    if falta:
        raise NvidiaErro(f"NVIDIA respondeu sem os campos {falta}")
    return out
