"""Jira pelo Gateway: as apps mandam os cards e o Gateway cria — com permissão por manifesto e auditoria.

Como cria (GATEWAY_JIRA_VIA no .env do Gateway):
  - "claude" (padrão): Claude Code em modo automático (`claude -p`) com o conector Atlassian da conta claude.ai do
    Felipe. Usa a assinatura (sem chave de API). Só vai para o Claude o texto dos cards.
  - "token": REST do Jira com GATEWAY_JIRA_URL + GATEWAY_JIRA_EMAIL + GATEWAY_JIRA_TOKEN.
  - "desligado": recusa (503) — a app guarda e reenvia depois.

Manifesto da app:
  "jira": {"project": "KAN", "parents": ["KAN-24"], "create_epics": true, "max_cards": 40}

Card (o que a app manda), na ordem de criação:
  {"ref": "E1"|null, "tipo": "Epic"|"Tarefa"|"Bug", "summary": "...", "description": "markdown",
   "parent": "KAN-24" | "{E1}" | null, "labels": ["..."]}
"{E1}" no parent/description é trocado pela chave real do card de ref E1 criado antes no mesmo pedido.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Optional

from . import audit, odisseu_fatias

TIPOS = {"Epic", "Tarefa", "Bug"}
STATUS = {"Tarefas pendentes", "Em andamento", "Concluído"}
SITE = os.environ.get("GATEWAY_JIRA_SITE", "feelipflose.atlassian.net")
_lock = threading.Lock()   # um pedido por vez (o Claude e o Jira não precisam de paralelismo aqui)


class JiraError(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status = status


def via() -> str:
    return os.environ.get("GATEWAY_JIRA_VIA", "claude").lower()


def _claude_bin() -> Optional[str]:
    return shutil.which("claude") or next(
        (p for p in (str(Path.home() / ".local/bin/claude"), "/opt/homebrew/bin/claude") if os.path.exists(p)), None)


def validar(app: dict, cards: list) -> dict:
    """Confere o pedido contra o manifesto. Devolve a config jira da app."""
    cfg = (app.get("manifest") or {}).get("jira") or {}
    if not app.get("admin") and not cfg.get("project"):
        raise JiraError(403, "a app não declarou 'jira.project' no manifesto")
    if not isinstance(cards, list) or not cards:
        raise JiraError(400, "'cards' precisa ser lista não vazia")
    if len(cards) > int(cfg.get("max_cards", 40)):
        raise JiraError(413, f"no máximo {cfg.get('max_cards', 40)} cards por pedido")
    parents = set(cfg.get("parents") or [])
    refs: set[str] = set()
    for i, c in enumerate(cards):
        if not isinstance(c, dict) or not str(c.get("summary", "")).strip():
            raise JiraError(400, f"card {i}: 'summary' obrigatório")
        if c.get("tipo") not in TIPOS:
            raise JiraError(400, f"card {i}: 'tipo' precisa ser um de {sorted(TIPOS)}")
        if c.get("status") and c["status"] not in STATUS:
            raise JiraError(400, f"card {i}: 'status' precisa ser um de {sorted(STATUS)}")
        if c["tipo"] == "Epic" and not (app.get("admin") or cfg.get("create_epics")):
            raise JiraError(403, "a app não pode criar épicos (jira.create_epics)")
        p = c.get("parent")
        if p:
            m = re.fullmatch(r"\{(\w+)\}", str(p))
            if m:
                if m.group(1) not in refs:
                    raise JiraError(400, f"card {i}: parent {p} aponta para um ref criado depois ou inexistente")
            elif not app.get("admin") and p not in parents:
                raise JiraError(403, f"card {i}: parent '{p}' fora de jira.parents da app")
        if c.get("ref"):
            refs.add(str(c["ref"]))
    return cfg


PROMPT = """Você é um robô de cadastro. Crie no Jira (site {site}, projeto {projeto}) EXATAMENTE os cards abaixo,
usando as ferramentas do Atlassian. Não crie nada além disso, não edite nada que já existe e não pergunte nada.

Regras:
- Crie na ordem da lista. Um card com "ref" (ex.: E1) terá a chave usada depois: onde aparecer "{{E1}}" no "parent"
  ou na "description" de outro card, troque pela chave real criada (ex.: KAN-123).
- issueType = "tipo", summary = "summary", description em markdown = "description", labels = "labels",
  parent = "parent" (quando não for null). Se o card tiver "status", logo depois de criar faça a transição
  para esse status (ex.: "Concluído").
- Pode criar vários cards em paralelo quando não dependem um do outro.
- ANTES de criar cada card, procure no projeto {projeto} um card com exatamente o mesmo summary (e o mesmo parent,
  quando houver) criado nos últimos 7 dias. Se existir, NÃO crie outro: use a chave dele (inclusive para os "{{ref}}")
  e siga para o próximo. Assim um pedido repetido depois de uma queda não duplica nada.

Cards (JSON):
{cards}

No final, responda SOMENTE com um JSON numa linha: {{"chaves": ["KAN-1", "KAN-2", ...]}} na mesma ordem da lista."""


def _via_claude(projeto: str, cards: list) -> tuple[list[str], dict]:
    exe = _claude_bin()
    if not exe:
        raise JiraError(503, "Claude Code não encontrado neste Mac")
    cwd = Path(os.environ.get("GATEWAY_DATA_DIR", "data")) / "claude_jira"
    cwd.mkdir(parents=True, exist_ok=True)
    prompt = PROMPT.format(site=SITE, projeto=projeto, cards=json.dumps(cards, ensure_ascii=False, indent=1))
    r = subprocess.run([exe, "-p", prompt, "--allowedTools", "mcp__claude_ai_Atlassian_MCP",
                        "--output-format", "json", "--max-turns", str(10 + 2 * len(cards)),
                        "--model", os.environ.get("GATEWAY_JIRA_MODEL", "sonnet")],
                       capture_output=True, text=True, timeout=900, cwd=cwd,
                       env={**os.environ, "PATH": os.environ.get("PATH", "") + ":/opt/homebrew/bin:/usr/local/bin"})
    try:
        d = json.loads(r.stdout)
    except ValueError:
        raise JiraError(502, f"claude -p falhou (código {r.returncode}): {(r.stderr or r.stdout)[-300:]}")
    if d.get("is_error"):
        res = str(d.get("result"))
        if any(p in res.lower() for p in ("session limit", "usage limit", "rate limit", "hit your limit")):
            # cota da assinatura do Claude acabou: 503 = guarde e reenvie depois (o reenvio não duplica)
            raise JiraError(503, f"cota do Claude esgotada; reenvie mais tarde: {res[:200]}")
        raise JiraError(502, f"Claude não concluiu: {res[:300]}")
    texto = str(d.get("result") or "")
    m = re.search(r"\{.*\"chaves\".*\}", texto, re.S)
    chaves = json.loads(m.group(0))["chaves"] if m else re.findall(r"\b[A-Z]+-\d+\b", texto)
    if not chaves:
        raise JiraError(502, f"Claude não devolveu as chaves criadas: {texto[:300]}")
    info = {"custo_estimado_usd": d.get("total_cost_usd"), "turnos": d.get("num_turns"),
            "obs": "assinatura claude.ai (custo estimado, não cobrado como API)"}
    return [str(c) for c in chaves], info


def _via_token(projeto: str, cards: list) -> tuple[list[str], dict]:
    import requests
    base = os.environ.get("GATEWAY_JIRA_URL", f"https://{SITE}").rstrip("/")
    auth = (os.environ.get("GATEWAY_JIRA_EMAIL", ""), os.environ.get("GATEWAY_JIRA_TOKEN", ""))
    if not all(auth):
        raise JiraError(503, "faltam GATEWAY_JIRA_EMAIL e GATEWAY_JIRA_TOKEN no .env do Gateway")
    reais: dict[str, str] = {}
    chaves: list[str] = []

    def troca(s):
        return re.sub(r"\{(\w+)\}", lambda m: reais.get(m.group(1), m.group(0)), s) if s else s

    def existente(c) -> Optional[str]:
        """Card igual (mesmo summary e parent) criado nos últimos 7 dias: reenvio depois de queda não duplica."""
        summ = c["summary"][:250].replace("\\", "\\\\").replace('"', '\\"')
        jql = f'project = {projeto} AND summary ~ "\\"{summ}\\"" AND created >= -7d'
        if c.get("parent"):
            jql += f" AND parent = {troca(c['parent'])}"
        try:
            r = requests.get(f"{base}/rest/api/2/search", params={"jql": jql, "fields": "summary"}, auth=auth, timeout=30)
            for it in (r.json().get("issues") or []) if r.status_code == 200 else []:
                if (it.get("fields") or {}).get("summary") == c["summary"][:250]:
                    return it["key"]
        except Exception:  # noqa: BLE001
            return None
        return None

    for c in cards:
        ja = existente(c)
        if ja:
            chaves.append(ja)
            if c.get("ref"):
                reais[str(c["ref"])] = ja
            continue
        f = {"project": {"key": projeto}, "summary": c["summary"][:250], "issuetype": {"name": c["tipo"]},
             "description": troca(c.get("description") or ""), "labels": c.get("labels") or []}
        if c.get("parent"):
            f["parent"] = {"key": troca(c["parent"])}
        r = requests.post(f"{base}/rest/api/2/issue", json={"fields": f}, auth=auth, timeout=30)
        if r.status_code >= 300:
            raise JiraError(502, f"Jira {r.status_code}: {r.text[:300]}")
        chaves.append(r.json()["key"])
        if c.get("status") and c["status"] != "Tarefas pendentes":
            tr = requests.get(f"{base}/rest/api/2/issue/{chaves[-1]}/transitions", auth=auth, timeout=30).json()
            alvo = next((t["id"] for t in tr.get("transitions", []) if (t.get("to") or {}).get("name") == c["status"]), None)
            if alvo:
                requests.post(f"{base}/rest/api/2/issue/{chaves[-1]}/transitions", json={"transition": {"id": alvo}},
                              auth=auth, timeout=30)
        if c.get("ref"):
            reais[str(c["ref"])] = chaves[-1]
    return chaves, {}


def ocupado() -> bool:
    """Um pedido de cards está em andamento (um `claude -p` pode levar minutos): não reiniciar o Gateway agora."""
    return _lock.locked()


def criar(app: dict, cards: list) -> dict:
    cfg = validar(app, cards)
    modo = via()
    if modo not in ("claude", "token"):
        raise JiraError(503, "Jira desligado no Gateway (GATEWAY_JIRA_VIA)")
    projeto = cfg.get("project") or "KAN"
    for c in cards:  # todo card leva o nome da app como label (rastreio)
        c["labels"] = sorted(set((c.get("labels") or []) + [app["name"]]))
        if c["tipo"] != "Epic":
            c["labels"] = odisseu_fatias.labels_na_porta(app["name"], c["summary"], c.get("description") or "", c["labels"])
    t0 = time.time()
    with _lock:
        try:
            chaves, info = (_via_claude if modo == "claude" else _via_token)(projeto, cards)
        except JiraError as e:
            audit.record("jira", "failed", app=app["name"], target=projeto, kind=modo, status="error", error=str(e),
                         latency_ms=int((time.time() - t0) * 1000))
            raise
        except subprocess.TimeoutExpired:
            audit.record("jira", "failed", app=app["name"], target=projeto, kind=modo, status="error",
                         error="tempo esgotado", latency_ms=int((time.time() - t0) * 1000))
            raise JiraError(504, "tempo esgotado criando os cards")
    audit.record("jira", "created", app=app["name"], target=projeto, ref=",".join(chaves)[:200], kind=modo,
                 latency_ms=int((time.time() - t0) * 1000))
    return {"ok": True, "chaves": chaves, "via": modo, "duration_s": round(time.time() - t0, 1), **info}
