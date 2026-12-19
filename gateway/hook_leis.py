"""Leis do Gateway como hook do Claude Code (PreToolUse e PostToolUse, ligado em .claude/settings.json).

Curso Claude Code 101: regra crítica escrita só no CLAUDE.md não é garantia; garantia é hook. Este hook recusa
(sai 2, com o motivo no stderr) o que as leis do CLAUDE.md proíbem:

  * editar arquivo com mudança não commitada no checkout que não foi esta sessão que mexeu (é de outra sessão);
  * mexer com modelo fora da fila: `ollama run/pull/rm…` ou a API de :11434 que gera, baixa ou apaga;
  * mostrar token: ler o `.env` com cat/grep/sed…, `echo $…TOKEN`, `printenv`/`env` sem filtro;
  * apagar dados em data/ ou derrubar tabela/banco.

O PostToolUse anota os arquivos que esta sessão editou (lista em arquivo temporário, por sessão), para que a
própria sessão possa seguir editando o que já mudou. Edição feita pelo Bash (sed, heredoc) não passa aqui.
Se o hook falhar por qualquer motivo, ele deixa passar: nunca trava a fila nem o trabalho.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

GATEWAY = Path(os.environ.get("GATEWAY_HOME", Path.home() / "Gateway"))
ESTADO = Path(tempfile.gettempdir()) / "gateway-hook-sessoes"
FERRAMENTAS_DE_EDICAO = ("Edit", "MultiEdit", "Write", "NotebookEdit")
IGNORAR = ("data/", "logs/")

_FIM = r"[^|;&\n]*"
_DADOS = r"(?:^|[\s'\"=])(?:\./)?data/|Gateway/data/"
_ENV = r"(?:^|[\s/'\"=])\.env(?![\w.-])"
_SEGREDO = "Nunca mostrar token: leia com config.env(...) dentro do script, sem imprimir."
REGRAS_BASH: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bollama\s+(run|pull|rm|cp|create|push|stop)\b"),
     "Tudo que mexe com modelo passa pela fila (gateway/ai_queue.py): não chame o ollama direto."),
    (re.compile(r"11434/api/(generate|chat|embed|embeddings|pull|delete|create|copy|push)\b"),
     "Tudo que mexe com modelo passa pela fila: não chame a API do Ollama direto (ler /api/ps e /api/tags pode)."),
    (re.compile(rf"\b(cat|head|tail|less|more|bat|grep|egrep|rg|sed|awk|strings|xxd|od|cut|sort)\b{_FIM}{_ENV}"),
     _SEGREDO),
    (re.compile(r"\b(echo|printf)\b[^|;&\n]*\$\{?\w*TOKEN"), _SEGREDO),
    (re.compile(r"(?:^|[;&|]\s*)(?:printenv|env)\s*(?:$|[;&|])|\bprintenv\s+\w*TOKEN"), _SEGREDO),
    (re.compile(rf"\b(rm|rmdir|unlink|shred|truncate)\b{_FIM}(?:{_DADOS})"),
     "Apagar com cuidado: dado em data/ só com o Felipe (peça para ele rodar com `!`)."),
    (re.compile(rf"\bfind\b{_FIM}(?:{_DADOS}){_FIM}-delete\b"),
     "Apagar com cuidado: dado em data/ só com o Felipe (peça para ele rodar com `!`)."),
    (re.compile(r"(?i)\bdrop\s+(table|database|schema)\b|\btruncate\s+table\b"),
     "Apagar com cuidado: DROP/TRUNCATE só com o Felipe; esquema muda pelo agente de banco (gateway/dba.py)."),
]


def arquivos_em_edicao(repo: Path = GATEWAY) -> list[str]:
    """Arquivos com mudança não commitada no checkout (pasta nova não rastreada vem com / no fim)."""
    r = subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "-z", "--ignore-submodules=all"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return []
    itens, partes = [], r.stdout.split("\0")
    pular = False
    for p in partes:
        if pular:
            pular = False
            continue
        if len(p) < 4:
            continue
        estado, caminho = p[:2], p[3:]
        if "R" in estado or "C" in estado:
            pular = True                  # no -z, renomeado traz o nome antigo na entrada seguinte
        if not caminho.startswith(IGNORAR):
            itens.append(caminho)
    return itens


def conflita(rel: str, em_edicao: list[str]) -> bool:
    pastas = tuple(p for p in em_edicao if p.endswith("/"))
    return rel in em_edicao or bool(pastas and rel.startswith(pastas))


def _arquivo_da_sessao(sessao: str) -> Path:
    return ESTADO / re.sub(r"[^\w-]", "_", sessao or "sem-sessao")


def editados(sessao: str) -> set[str]:
    try:
        return set(_arquivo_da_sessao(sessao).read_text().splitlines())
    except OSError:
        return set()


def marcar(sessao: str, relativo: str) -> None:
    ESTADO.mkdir(parents=True, exist_ok=True)
    with _arquivo_da_sessao(sessao).open("a") as f:
        f.write(relativo + "\n")


def relativo_ao_checkout(caminho: str, raiz: Path = GATEWAY) -> str | None:
    try:
        return Path(caminho).expanduser().resolve().relative_to(raiz.resolve()).as_posix()
    except ValueError:
        return None


def checar_edicao(caminho: str, sessao: str, em_edicao: list[str] | None = None,
                  raiz: Path = GATEWAY) -> str | None:
    rel = relativo_ao_checkout(caminho, raiz)
    if rel is None or rel in editados(sessao) or not Path(caminho).expanduser().exists():
        return None                       # arquivo que ainda não existe não é trabalho de ninguém
    em = arquivos_em_edicao(raiz) if em_edicao is None else em_edicao
    if conflita(rel, em):
        return (f"{rel} tem mudança não commitada de outra sessão ({raiz}): não edite. "
                "Combine com o Felipe ou espere a outra sessão commitar.")
    return None


def checar_bash(comando: str) -> str | None:
    for padrao, motivo in REGRAS_BASH:
        if padrao.search(comando or ""):
            return motivo
    return None


def avaliar(evento: dict) -> str | None:
    nome, entrada = evento.get("tool_name"), evento.get("tool_input") or {}
    sessao = evento.get("session_id") or ""
    if nome in FERRAMENTAS_DE_EDICAO:
        caminho = entrada.get("file_path") or entrada.get("notebook_path")
        if not caminho:
            return None
        if evento.get("hook_event_name") == "PostToolUse":
            rel = relativo_ao_checkout(caminho)
            if rel:
                marcar(sessao, rel)
            return None
        return checar_edicao(caminho, sessao)
    if nome == "Bash" and evento.get("hook_event_name") == "PreToolUse":
        return checar_bash(entrada.get("command", ""))
    return None


def main() -> int:
    try:
        motivo = avaliar(json.load(sys.stdin))
    except Exception:          # hook quebrado não pode parar o trabalho
        return 0
    if motivo:
        print(f"Bloqueado pelas leis do Gateway (gateway/hook_leis.py): {motivo}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
