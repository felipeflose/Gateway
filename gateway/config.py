"""Configuração do Gateway: .env + caminhos. Nada de segredo hardcoded."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_env(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip("'\"")
        os.environ.setdefault(k, v)


_load_env(ROOT / ".env")


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


HOST = env("GATEWAY_HOST", "127.0.0.1")
PORT = int(env("GATEWAY_PORT", "3050"))
DATA_DIR = Path(env("GATEWAY_DATA_DIR", str(ROOT / "data")))
if not DATA_DIR.is_absolute():
    DATA_DIR = (ROOT / DATA_DIR).resolve()
DB_PATH = DATA_DIR / "gateway.db"

ADMIN_TOKEN = env("ADMIN_TOKEN")
INTERNAL_TOKEN = env("INTERNAL_TOKEN")
WHATSAPP_SIDECAR_URL = env("WHATSAPP_SIDECAR_URL", "http://127.0.0.1:3051").rstrip("/")
OLLAMA_URL = env("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OPENMETADATA_URL = env("OPENMETADATA_URL", "http://localhost:8585/api/v1").rstrip("/")
OPENMETADATA_USER = env("OPENMETADATA_USER", "admin@open-metadata.org")
OPENMETADATA_PASSWORD = env("OPENMETADATA_PASSWORD", "admin")
AUDIT_RETENTION_DAYS = int(env("AUDIT_RETENTION_DAYS", "90"))
AI_IO_RETENTION_DAYS = int(env("AI_IO_RETENTION_DAYS", "7"))
WEBHOOK_MAX_ATTEMPTS = int(env("WEBHOOK_MAX_ATTEMPTS", "8"))
WA_GLOBAL_SEND_PER_MIN = int(env("WA_GLOBAL_SEND_PER_MIN", "40"))
LEGACY_CLIENT = env("LEGACY_CLIENT", "")

# Processos que o "Parar tudo" nunca derruba
PROTECTED_LABELS = {"com.flose.gateway", "com.flose.gateway-whatsapp"}
PROTECTED_PROCESS_HINTS = ("postgres", "openmetadata", "opensearch", "gateway.main")

DATA_DIR.mkdir(parents=True, exist_ok=True)
