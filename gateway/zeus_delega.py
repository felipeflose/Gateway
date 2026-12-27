"""Acha o dono do assunto e delega a decisão quando o Zeus não sabe."""
import json
import re

SEM_VOLTA = re.compile(r"\b(apag|exclu|delet|remov)\w*", re.I)
DONOS = (("odisseu", r"\bcards?\b"), ("talos", r"\b(mem[oó]ria|swap|calor|temperatura|quente)\b"),
         ("cerbero", r"\b(fila|processos?)\b"), ("prometeu", r"\bmodelos?\b"))


def dono(pergunta: str) -> str | None:
    if not pergunta or SEM_VOLTA.search(pergunta):
        return None
    for nome, padrao in DONOS:
        if re.search(padrao, pergunta, re.I):
            return nome
    return None


def decidir(agente: str, pergunta: str, pedir=None) -> dict | None:
    d = dono(pergunta)
    if not d or d == agente:
        return None
    if pedir is None:
        from .panteao import pedir_llm as pedir
    prompt = (
        f"Você é o {d}, dono do assunto. O Zeus não soube decidir.\n"
        f"Agente: {agente}\n"
        f"Pergunta: {pergunta[:600]}\n"
        'Responda só com JSON: {"aprova": true ou false, "porque": "..."}. '
        'Se não souber, comece "porque" com "NAO SEI:".'
    )
    r = pedir("zeus", prompt, "delegação para " + d)
    if not r or not r.get("ok"):
        return None
    m = re.search(r"\{.*\}", str(r.get("response") or ""), re.S)
    if not m:
        return None
    try:
        dado = json.loads(m.group(0))
    except (ValueError, TypeError):
        return None
    if not isinstance(dado, dict) or not isinstance(dado.get("aprova"), bool):
        return None
    porque = str(dado.get("porque") or "").strip()
    if porque.upper().startswith(("NAO SEI", "NÃO SEI")):
        return None
    return {"aprova": dado["aprova"], "porque": porque, "quem": d}
