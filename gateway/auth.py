"""Dependências de autenticação do FastAPI."""
from __future__ import annotations

import hmac
from typing import Optional

from fastapi import Header, HTTPException, Request

from . import audit, config, registry


def _bearer(authorization: Optional[str]) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return ""


def is_admin_token(token: str) -> bool:
    return bool(config.ADMIN_TOKEN) and bool(token) and hmac.compare_digest(token, config.ADMIN_TOKEN)


def require_admin(request: Request, authorization: Optional[str] = Header(None)) -> str:
    tok = _bearer(authorization) or request.cookies.get("gw_admin", "")
    if not is_admin_token(tok):
        raise HTTPException(401, "token admin inválido")
    return "admin"


def require_internal(x_internal_token: Optional[str] = Header(None)) -> None:
    if not config.INTERNAL_TOKEN or not x_internal_token or not hmac.compare_digest(
            x_internal_token, config.INTERNAL_TOKEN):
        raise HTTPException(401, "token interno inválido")


def require_app(authorization: Optional[str] = Header(None)) -> dict:
    """App ativa dona do token. Admin também passa (como app virtual 'admin', sem restrições)."""
    tok = _bearer(authorization)
    if is_admin_token(tok):
        return {"name": "admin", "status": "active", "admin": True, "manifest": {}}
    app = registry.app_for_token(tok)
    if not app:
        raise HTTPException(401, "token ausente ou inválido: registre a app (gw register)")
    if app["status"] != "active":
        audit.record("core", "denied_blocked", app=app["name"], status="denied")
        raise HTTPException(403, f"app '{app['name']}' está bloqueada no gateway")
    return app
