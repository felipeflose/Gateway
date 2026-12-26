"""Zeus aceita o que a esteira aprovou (Felipe, 25/12/2026: "quem vai aceitar eh zeus, e se ele tiver duvidas,
ele me fala").

Sem sinal de risco, o Zeus aplica. Com qualquer um dos sinais abaixo ele não aplica: avisa o Felipe no grupo,
uma vez por card, e o card fica na aba Esteira com o botão de aplicar. Regra fixa, sem modelo: dá para ler e
conferir por que ele parou.
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import threading
import time

from . import ambiente, audit, db, whatsapp

log = logging.getLogger("gateway.zeus_aceite")

KV = "zeus_aceite"
RONDA_S = 120
MAX_APAGADAS = 20
SEM_LIDER = "sem tech lead instalado"
DOCUMENTO = (".md", ".txt", ".rst")
SENSIVEL = re.compile(r"(^|/)(\.env|.*(auth|secret|token|senha|password|credential).*|requirements[^/]*\.txt|"
                      r"pyproject\.toml|package(-lock)?\.json|migrations?/.*|.*\.(sh|plist|sql))($|/)", re.I)
DESTRUTIVO = re.compile(r"rm\s+-[rf]{2}|rmtree|os\.remove|\.unlink\(|DROP\s+(TABLE|DATABASE)|DELETE\s+FROM|"
                        r"os\.system|shell\s*=\s*True|git\s+(push|reset\s+--hard)", re.I)

_trava = threading.Lock()


def _git(pasta, *a) -> str:
    return subprocess.run(["git", "-C", str(pasta), "-c", "core.quotepath=off", *a],
                          check=True, capture_output=True, text=True, errors="replace").stdout


def _e_teste(nome: str) -> bool:
    return nome.startswith("tests/") or "/tests/" in nome


def duvidas(pasta, ex: dict) -> list[str]:
    """Por que o Zeus não aplicaria este card sozinho. Lista vazia: pode aplicar."""
    ramo = f"esteira/{ex['key']}"
    faixa = f"HEAD...{ramo}"
    try:
        atual = _git(pasta, "rev-parse", "--abbrev-ref", "HEAD").strip()
        estados = _git(pasta, "diff", "--no-renames", "--name-status", faixa).splitlines()
        numeros = _git(pasta, "diff", "--no-renames", "--numstat", faixa).splitlines()
        patch = _git(pasta, "diff", "--no-renames", faixa)
    except (subprocess.CalledProcessError, OSError):
        return [f"o ramo {ramo} sumiu ou não dá para ler"]
    out = []
    if atual not in ("main", "master"):
        out.append(f"a app está no ramo {atual}, não na main")
    if (ex.get("motivo") or "").startswith(SEM_LIDER):
        out.append("ninguém fez a revisão do código")
    arquivos = [linha.split("\t", 1) for linha in estados]
    if not arquivos:
        out.append("o ramo não muda nada")
    for estado_, nome in arquivos:
        if estado_ == "D":
            out.append(f"apaga o arquivo {nome}")
        elif estado_ == "M" and _e_teste(nome):
            out.append(f"mexe em teste que já existia ({nome})")
        if SENSIVEL.search(nome):
            out.append(f"mexe em arquivo sensível ({nome})")
    apagadas = 0
    for linha in numeros:
        _, menos, nome = linha.split("\t", 2)
        if menos != "-" and not _e_teste(nome) and not nome.endswith(DOCUMENTO):
            apagadas += int(menos)
    if apagadas > MAX_APAGADAS:
        out.append(f"apaga {apagadas} linhas de código que já existia")
    nome = ""
    for linha in patch.splitlines():
        if linha.startswith("+++ "):
            nome = linha[6:]
        elif linha.startswith("+") and not _e_teste(nome) and not nome.endswith(DOCUMENTO) and DESTRUTIVO.search(linha):
            out.append(f"comando destrutivo ou de sistema em {nome}")
            break
    fora_do_teste = [n for _, n in arquivos if not _e_teste(n)]
    if fora_do_teste and all(n.endswith(DOCUMENTO) for n in fora_do_teste):
        out.append("só documento mudou: o teste não prova que o texto é verdade")
    return out


def estado() -> dict:
    """Os cards em que o Zeus tem dúvida, para o painel."""
    return {k: v for k, v in (db.kv_get(KV) or {}).items() if v.get("motivos")}


def recusar(key: str, porque: str = "", jira=None) -> dict:
    """O card aprovado que não vai entrar: sai da espera e volta para as pendentes. O ramo fica guardado."""
    with _trava:
        lista = db.kv_get("sdlc_execucoes") or []
        ex = next((e for e in lista if e["key"] == key and e.get("status") == "aprovado"), None)
        if not ex:
            raise ValueError(f"{key} não está aprovado")
        if jira is None:
            from . import sdlc_agente
            jira = sdlc_agente._jira()
        porque = porque or "; ".join((estado().get(key) or {}).get("motivos") or []) or "recusado na revisão"
        ex.update(status="reprovado", motivo=f"Recusado: {porque}")
        db.kv_set("sdlc_execucoes", lista)
        db.kv_set(KV, {k: v for k, v in (db.kv_get(KV) or {}).items() if k != key})
        audit.record("zeus", "recusa", app=ex.get("app"), target=key)
        jira.tirar_label(key, "pronto-para-ia")          # sem isso a esteira pega o mesmo card de novo
        jira.mover(key, "Tarefas pendentes")
        jira.comentar(key, f"Zeus: recusado, não foi aplicado. Motivo: {porque}. O ramo esteira/{key} fica guardado.")
        return ex


def ronda(aplicar=None, pasta=None) -> dict:
    """Uma passada pelos aprovados. Devolve o que aplicou e as dúvidas novas."""
    with _trava:
        if aplicar is None or pasta is None:
            from . import sdlc_agente
            aplicar = aplicar or (lambda key: sdlc_agente.aplicar(key, sdlc_agente._jira()))
            pasta = pasta or sdlc_agente._pasta
        antes, agora, aplicados, novas = db.kv_get(KV) or {}, {}, [], {}
        for ex in [e for e in db.kv_get("sdlc_execucoes") or [] if e.get("status") == "aprovado"]:
            key, velho = ex["key"], antes.get(ex["key"]) or {}
            mesmo = velho.get("inicio") == ex.get("inicio")
            if mesmo and (velho.get("no_jano") or velho.get("falhou")):
                agora[key] = velho
                continue
            base = {"app": ex.get("app"), "inicio": ex.get("inicio"), "em": time.time()}
            falhou = False
            try:
                motivos = duvidas(pasta(ex["app"]), ex)
                if not motivos:
                    feito = aplicar(key)
                    audit.record("zeus", "aceite", app=ex.get("app"), target=key)
                    if feito.get("status") == "aplicado":
                        aplicados.append(key)
                    else:                       # entrou na fila do Jano
                        agora[key] = {**base, "no_jano": True}
                    continue
            except Exception as e:  # noqa: BLE001
                log.warning("Zeus: não apliquei %s", key, exc_info=True)
                motivos, falhou = [f"não consegui aplicar: {str(e)[:200]}"], True
            agora[key] = {**base, "motivos": motivos, "falhou": falhou,
                          "avisado": mesmo and velho.get("avisado", False) and velho.get("motivos") == motivos}
            if not agora[key]["avisado"]:
                novas[key] = agora[key]
        if novas:
            linhas = "\n".join(f"• *{k}* ({v['app']}): {'; '.join(v['motivos'][:3])}" for k, v in novas.items())
            if whatsapp.notify_admin(f"⚡ *Zeus* tem dúvida e não aplicou:\n{linhas}\n"
                                     "Para aceitar, use o botão na aba Esteira.", key="zeus-aceite-" + "-".join(novas)):
                for v in novas.values():
                    v["avisado"] = True
        db.kv_set(KV, agora)
        return {"aplicados": aplicados, "duvidas": novas}


def _laco() -> None:
    while True:
        time.sleep(RONDA_S)
        try:
            ronda()
        except Exception:  # noqa: BLE001
            log.warning("Zeus: a ronda de aceite falhou", exc_info=True)


def start() -> threading.Thread | None:
    """Só na prod: QA e dev leem os mesmos repos das apps e não podem juntar nada neles."""
    if os.environ.get("GATEWAY_ZEUS_ACEITE", "1") == "0" or ambiente.ambiente(os.environ) != "prod":
        return None
    th = threading.Thread(target=_laco, name="zeus-aceite", daemon=True)
    th.start()
    return th
