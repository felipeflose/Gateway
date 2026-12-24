"""Em que ambiente o Gateway está (dev, qa ou prod) e o que muda entre eles. Lei: docs/LEI_AMBIENTES.md."""
from __future__ import annotations

import re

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


# O que age no Mac ou no mundo de verdade mesmo quando o banco é a cópia: fora da prod não se executa.
_NA_MAQUINA = re.compile(
    r"^/(v1/procs/|v1/disk/ensure|v1/jira/|v1/admin/(backup|disco/)"
    r"|v1/admin/cerbero/(liberar-ram|limpar-zumbis|instalar-arma|rodar)"
    r"|v1/admin/(atlas|cura|hercules|iris|odisseu)/(iolau/)?rodar|v1/admin/hercules/iolau/rodar"
    r"|v1/admin/panteao/[^/]+/rodar|v1/ai/provas-codigo/)")


def mexe_na_maquina(metodo: str, caminho: str) -> bool:
    return metodo.upper() not in ("GET", "HEAD", "OPTIONS") and bool(_NA_MAQUINA.match(caminho))
