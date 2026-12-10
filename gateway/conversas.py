"""Conversas do Claude Code no banco (02/12/2026, Felipe: "até os prompts que a gente está conversando aqui, você
deveria registrar no banco... tem que ter o laço completo de tudo").

O Claude Code guarda cada sessão em `~/.claude/projects/<projeto>/<sessão>.jsonl` (uma linha por evento: pedido do
Felipe, resposta, ferramenta). A cada 5 min o Gateway lê o que foi acrescentado em cada arquivo (guarda até onde leu
em kv) e grava cada linha em `claude_conversas`: a linha inteira (`bruto`) e o texto já extraído (`texto`).
Idempotente: a chave é sessão + uuid da linha (ou arquivo + número da linha), então ler de novo não duplica.
Só no banco local; desligar: GATEWAY_CONVERSAS=0. Status: GET /v1/admin/conversas.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

from . import db

log = logging.getLogger("gateway.conversas")

KV = "conversas_lidas"          # {arquivo: bytes já lidos}
INTERVALO_S = 300
_lock = threading.Lock()


def pasta() -> Path:
    return Path(os.environ.get("GATEWAY_CONVERSAS_DIR", str(Path.home() / ".claude" / "projects")))


def _texto(msg: Any) -> str:
    """O texto legível de uma mensagem: texto, chamada de ferramenta (nome + entrada) e resultado de ferramenta."""
    if isinstance(msg, str):
        return msg
    if not isinstance(msg, list):
        return ""
    partes = []
    for b in msg:
        if not isinstance(b, dict):
            continue
        tipo = b.get("type")
        if tipo == "text":
            partes.append(b.get("text") or "")
        elif tipo == "tool_use":
            partes.append(f"[ferramenta {b.get('name')}] {json.dumps(b.get('input'), ensure_ascii=False)[:4000]}")
        elif tipo == "tool_result":
            c = b.get("content")
            partes.append("[resultado] " + (_texto(c) if isinstance(c, list) else str(c or "")))
    return "\n".join(p for p in partes if p)


def _linha(ev: dict, arquivo: Path, n: int, projeto: str) -> tuple:
    msg = ev.get("message") if isinstance(ev.get("message"), dict) else {}
    sessao = ev.get("sessionId") or arquivo.stem
    uid = ev.get("uuid") or hashlib.sha1(f"{arquivo}:{n}".encode()).hexdigest()[:20]
    texto = _texto(msg.get("content")) if msg else (ev.get("content") if isinstance(ev.get("content"), str) else "")
    return (f"{sessao}:{uid}", sessao, projeto, str(arquivo), n, ev.get("type"), msg.get("role"),
            ev.get("timestamp"), (texto or "").replace("\x00", ""), json.dumps(ev, ensure_ascii=False), time.time())


def ler_arquivo(arquivo: Path, lidos: dict) -> int:
    """Grava as linhas novas do arquivo. Devolve quantas linhas leu."""
    inicio = int(lidos.get(str(arquivo), 0))
    tamanho = arquivo.stat().st_size
    if tamanho < inicio:            # arquivo reescrito: lê de novo (a chave impede duplicar)
        inicio = 0
    if tamanho == inicio:
        return 0
    projeto = arquivo.relative_to(pasta()).parts[0] if arquivo.is_relative_to(pasta()) else arquivo.parent.name
    with arquivo.open("rb") as f:
        f.seek(inicio)
        dados = f.read()
    fim = dados.rfind(b"\n")
    if fim < 0:                     # linha ainda sendo escrita
        return 0
    n_base = int(lidos.get(f"{arquivo}#linhas", 0)) if inicio else 0
    feitas = 0
    for i, crua in enumerate(dados[:fim].split(b"\n")):
        if not crua.strip():
            continue
        try:
            ev = json.loads(crua)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        linha = _linha(ev, arquivo, n_base + i, projeto)
        db.execute("INSERT OR IGNORE INTO claude_sessoes(sessao, projeto, arquivo, inicio) VALUES (?,?,?,?)",
                   (linha[1], projeto, str(arquivo), ev.get("timestamp")))
        if ev.get("timestamp"):
            db.execute("UPDATE claude_sessoes SET fim=? WHERE sessao=? AND (fim IS NULL OR fim < ?)",
                       (ev["timestamp"], linha[1], ev["timestamp"]))
        db.execute("INSERT OR IGNORE INTO claude_conversas(chave, sessao, projeto, arquivo, linha, tipo, papel, ts, "
                   "texto, bruto, gravado_em) VALUES (?,?,?,?,?,?,?,?,?,?,?)", linha)
        feitas += 1
    lidos[str(arquivo)] = inicio + fim + 1
    lidos[f"{arquivo}#linhas"] = n_base + dados[:fim].count(b"\n") + 1
    return feitas


def sincronizar() -> dict:
    with _lock:
        t0 = time.time()
        lidos = db.kv_get(KV, {}) or {}
        linhas, arquivos = 0, 0
        for arq in sorted(pasta().rglob("*.jsonl")):
            try:
                n = ler_arquivo(arq, lidos)
            except OSError as e:
                log.warning("conversas: %s: %s", arq, e)
                continue
            if n:
                linhas += n
                arquivos += 1
                db.kv_set(KV, lidos)            # salva por arquivo: se cair no meio, continua de onde parou
        res = {"linhas": linhas, "arquivos": arquivos, "segundos": round(time.time() - t0, 1), "em": t0}
        db.kv_set("conversas_ultima", res)
        return res


def estado() -> dict:
    tot = db.one("SELECT COUNT(*) n, COUNT(DISTINCT sessao) s FROM claude_conversas") or {}
    return {"linhas": tot.get("n", 0), "sessoes": tot.get("s", 0), "ultima": db.kv_get("conversas_ultima", None)}


def _loop() -> None:
    while True:
        try:
            sincronizar()
        except Exception:  # noqa: BLE001
            log.exception("erro gravando as conversas")
        time.sleep(INTERVALO_S)


def start_worker() -> None:
    if os.environ.get("GATEWAY_CONVERSAS", "1") == "0":
        return
    threading.Thread(target=_loop, daemon=True, name="gateway-conversas").start()
