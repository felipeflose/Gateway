"""A lei dos ambientes vai na frente de todo pedido de agente à fila de IA (docs/LEI_AMBIENTES.md)."""
from __future__ import annotations

from pathlib import Path

DOCUMENTO = Path(__file__).resolve().parent.parent / "docs" / "LEI_AMBIENTES.md"
# Só agentes: o coder da esteira (`sdlc`), as provas de modelo e as apps recebem o pedido como mandaram.
AGENTES = {"atlas", "odisseu", "semideus", "cerbero", "hestia", "egide", "hermes", "prometeu", "argos", "mnemosine",
           "nemesis", "arquimedes", "demeter", "socrates", "jano", "caronte", "olimpo", "hercules", "iolau", "asclepio"}


def com_lei(categoria, payload: dict, texto: str | None = None) -> dict:
    if categoria not in AGENTES:
        return payload
    if texto is None:
        texto = DOCUMENTO.read_text(encoding="utf-8").strip() if DOCUMENTO.is_file() else ""
    if not texto:
        return payload
    if "prompt" in payload:
        if payload["prompt"].startswith(texto):
            return payload
        return {**payload, "prompt": f"{texto}\n\n{payload['prompt']}"}
    if "messages" in payload:
        sistema = {"role": "system", "content": texto}
        if payload["messages"][:1] == [sistema]:
            return payload
        return {**payload, "messages": [sistema, *payload["messages"]]}
    return payload
