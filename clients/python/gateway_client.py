"""
gateway_client.py — cliente mínimo do Gateway (copie para a sua app; só depende de `requests`).

    from gateway_client import Gateway
    gw = Gateway()                                   # lê GATEWAY_URL e GATEWAY_TOKEN do ambiente
    texto = gw.generate("qwen2.5:7b", "Resuma: ...", category="resumos")
    vetores = gw.embed("nomic-embed-text", ["a", "b"])
    gw.send_text("Pronto ✅")                        # vai para o grupo da app (whatsapp.group)
    gw.send_document("/caminho/relatorio.pdf", caption="Relatório")
    with gw.external("gemini", "gemini-2.5-flash") as uso:   # IA externa: pede licença e reporta o uso
        resp = chamar_gemini(...)
        uso.report(input_tokens=..., output_tokens=..., cost_usd=...)

Webhook (mensagens do grupo): valide a assinatura com `Gateway.verify_signature(corpo_bytes, header)`.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any, Optional

import requests


class GatewayError(RuntimeError):
    pass


class Gateway:
    def __init__(self, url: Optional[str] = None, token: Optional[str] = None, timeout: float = 600):
        self.url = (url or os.getenv("GATEWAY_URL", "http://127.0.0.1:3050")).rstrip("/")
        self.token = token or os.getenv("GATEWAY_TOKEN", "")
        if not self.token:
            raise GatewayError("GATEWAY_TOKEN ausente: registre a app (scripts/gw register gateway.app.json)")
        self.timeout = timeout
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})

    def _call(self, method: str, path: str, body: Any = None, timeout: Optional[float] = None) -> dict:
        r = self.s.request(method, f"{self.url}{path}", json=body, timeout=timeout or self.timeout)
        try:
            data = r.json()
        except ValueError:
            data = {"error": r.text}
        if r.status_code >= 400:
            raise GatewayError(f"{r.status_code}: {data.get('error') or data.get('detail')}")
        return data

    # ---------- IA (sempre pela fila) ----------
    def generate(self, model: str, prompt: str, *, category: Optional[str] = None, title: str = "",
                 format: Optional[str] = None, options: Optional[dict] = None, system: Optional[str] = None,
                 client_ref: Optional[str] = None, timeout: float = 600) -> Any:
        body = {"model": model, "prompt": prompt, "category": category, "title": title, "options": options or {},
                "timeout": timeout, "client_ref": client_ref}
        if format:
            body["format"] = format
        if system:
            body["system"] = system
        d = self._call("POST", "/v1/ai/generate", body, timeout=timeout + 30)
        out = d.get("response", "")
        if format == "json":
            try:
                return json.loads(out)
            except ValueError:
                return {"raw_text": out}
        return out

    def chat(self, model: str, messages: list[dict], **kw) -> dict:
        d = self._call("POST", "/v1/ai/chat", {"model": model, "messages": messages, **kw},
                       timeout=kw.get("timeout", 600) + 30)
        return d.get("message") or {}

    def embed(self, model: str, texts: list[str], **kw) -> list[list[float]]:
        return self._call("POST", "/v1/ai/embed", {"model": model, "input": texts, **kw}).get("embeddings", [])

    def external(self, provider: str, model: str, reason: str = "") -> "_ExternalUse":
        return _ExternalUse(self, provider, model, reason)

    # ---------- WhatsApp ----------
    def send_text(self, text: str, to: Optional[str] = None, quoted_id: Optional[str] = None,
                  client_ref: Optional[str] = None) -> dict:
        return self._call("POST", "/v1/whatsapp/send-text",
                          {"text": text, "to": to, "quoted_id": quoted_id, "client_ref": client_ref})

    def send_video(self, path: str, caption: str = "", to: Optional[str] = None, client_ref: Optional[str] = None) -> dict:
        return self._call("POST", "/v1/whatsapp/send-video",
                          {"video_path": os.path.abspath(path), "caption": caption, "to": to, "client_ref": client_ref},
                          timeout=900)

    def send_document(self, path: str, caption: str = "", filename: Optional[str] = None,
                      mimetype: Optional[str] = None, to: Optional[str] = None) -> dict:
        return self._call("POST", "/v1/whatsapp/send-document",
                          {"file_path": os.path.abspath(path), "caption": caption, "filename": filename,
                           "mimetype": mimetype, "to": to}, timeout=300)

    def download_media(self, message_id: str) -> dict:
        return self._call("POST", "/v1/whatsapp/media/download", {"message_id": message_id}, timeout=300)

    def admin_notice(self, text: str) -> bool:
        """Aviso curto no grupo admin (use para falhas que pedem atenção humana)."""
        return bool(self._call("POST", "/v1/whatsapp/admin-notice", {"text": text}).get("ok"))

    # ---------- catálogo ----------
    def register_table(self, service: str, database: str, schema: str, table: dict, service_type: str = "Postgres"):
        return self._call("POST", "/v1/catalog/tables", {"service": service, "database": database, "schema": schema,
                                                        "table": table, "service_type": service_type})

    def add_lineage(self, from_fqn: str, to_fqn: str, from_type: str = "table", to_type: str = "table",
                    description: str = "", pipeline_fqn: Optional[str] = None):
        return self._call("POST", "/v1/catalog/lineage", {"from_fqn": from_fqn, "to_fqn": to_fqn,
                                                         "from_type": from_type, "to_type": to_type,
                                                         "description": description, "pipeline_fqn": pipeline_fqn})

    def me(self) -> dict:
        return self._call("GET", "/v1/me")

    # ---------- webhook ----------
    @staticmethod
    def verify_signature(body: bytes, signature_header: str, token: Optional[str] = None) -> bool:
        """HMAC-SHA256 do corpo com a chave sha256(token) em hex. Compare antes de processar."""
        token = token or os.getenv("GATEWAY_TOKEN", "")
        key = hashlib.sha256(token.encode()).hexdigest().encode()
        expected = "sha256=" + hmac.new(key, body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature_header or "")


class _ExternalUse:
    def __init__(self, gw: Gateway, provider: str, model: str, reason: str):
        self.gw, self.provider, self.model, self.reason = gw, provider, model, reason
        self.permit_id = None
        self._reported = False

    def __enter__(self):
        self.permit_id = self.gw._call("POST", "/v1/ai/permit", {"provider": self.provider, "model": self.model,
                                                                 "reason": self.reason})["permit_id"]
        return self

    def report(self, input_tokens: int = 0, output_tokens: int = 0, cost_usd: float = 0.0, status: str = "ok"):
        self.gw._call("POST", "/v1/ai/usage", {"permit_id": self.permit_id, "input_tokens": input_tokens,
                                               "output_tokens": output_tokens, "cost_usd": cost_usd, "status": status})
        self._reported = True

    def __exit__(self, exc_type, exc, tb):
        if not self._reported:
            self.report(status="error" if exc else "ok")
        return False
