"""Em que ambiente o Gateway está (dev, qa ou prod) e o que muda entre eles. Lei: docs/LEI_AMBIENTES.md."""
from __future__ import annotations

AMBIENTES = {"prod": (3050, "gateway_db"), "qa": (3060, "gateway_qa_db"), "dev": (3070, "gateway_dev_db")}


def ambiente(env) -> str:
    """Sem a variável é a prod (como sempre foi); valor desconhecido é dev, que não toca em nada de fora."""
    nome = env.get("GATEWAY_AMBIENTE", "").strip().lower() or "prod"
    return nome if nome in AMBIENTES else "dev"


def porta(env) -> int:
    return AMBIENTES[ambiente(env)][0]


def banco(env) -> str:
    return AMBIENTES[ambiente(env)][1]


def copias(env) -> frozenset[str]:
    """As cópias de QA e de dev (menos a do próprio ambiente): descartáveis, fora da saúde e da auditoria.
    O banco da prod nunca é cópia."""
    return frozenset(AMBIENTES[a][1] for a in ("qa", "dev")) - {banco(env)}


def efeitos_externos(env) -> bool:
    """WhatsApp, Jira, agentes e Ollama compartilhado: só a prod."""
    return ambiente(env) == "prod"
