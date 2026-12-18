"""
gateway_client.py — cliente mínimo do Gateway (copie para a sua app; só depende de `requests`).

    from gateway_client import Gateway
    gw = Gateway()                                   # lê GATEWAY_URL e GATEWAY_TOKEN do ambiente
    texto = gw.generate("qwen2.5:7b", "Resuma: ...", category="resumos", title="Resumo do relatório", acao="resumir")
    vetores = gw.embed("nomic-embed-text", ["a", "b"])
    gw.send_text("Pronto ✅")                        # vai para o grupo da app (whatsapp.group)
    gw.send_document("/caminho/relatorio.pdf", caption="Relatório")
    with gw.external("gemini", "gemini-2.5-flash") as uso:   # IA externa: pede licença e reporta o uso
        resp = chamar_gemini(...)
        uso.report(input_tokens=..., output_tokens=..., cost_usd=...)
    with gw.reserva_memoria(12, "render do vídeo"):          # trabalho pesado fora da fila: o Mac não trava
        renderizar()
    gw.garantir_disco(5, "baixar dataset")                   # vai gravar muito: o Gateway abre espaço antes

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


class GatewayConnectionError(GatewayError):
    pass


class GatewayTimeoutError(GatewayError):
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
        try:
            r = self.s.request(method, f"{self.url}{path}", json=body, timeout=timeout or self.timeout)
        except requests.Timeout as e:
            raise GatewayTimeoutError(f"timeout ({timeout or self.timeout}s) ao chamar {path}") from e
        except requests.ConnectionError as e:
            raise GatewayConnectionError(f"conexão recusada ao chamar {path} (Gateway fora do ar?)") from e
        try:
            data = r.json()
        except ValueError:
            data = {"error": r.text}
        if r.status_code >= 400:
            raise GatewayError(f"{r.status_code}: {data.get('error') or data.get('detail')}")
        return data

    def _ia(self, path: str, body: dict, timeout: float) -> dict:
        """Pede à fila e acompanha pelo id. A fila mora no banco do Gateway: se ele reiniciar no meio, o pedido
        continua lá; aqui só esperamos ele voltar e reconsultamos (a app não vê erro)."""
        import time
        fim = time.time() + timeout + 120                 # +120 s: o tempo de um reinício do Gateway
        while True:
            try:
                d = self._call("POST", path, {**body, "wait": False}, timeout=30)
                break
            except (requests.ConnectionError, requests.Timeout, GatewayConnectionError, GatewayTimeoutError):
                if time.time() > fim:
                    raise GatewayError("Gateway fora do ar ou timeout")
                time.sleep(2)
        if d.get("duplicate") and d.get("status") not in ("queued", "running"):
            return d                                       # mesmo client_ref já concluído: o resultado veio junto
        tid, espera = d["task_id"], 0.2
        while True:
            try:
                t = self._call("GET", f"/v1/ai/tasks/{tid}", timeout=30)
                if t.get("status") == "completed":
                    return t
                if t.get("status") in ("failed", "cancelled"):
                    raise GatewayError(f"{tid}: {t.get('error') or t.get('status')}")
                # esperar na fila não conta contra o prazo (apps P4/P5 ficam atrás das outras): o prazo só corre
                # depois que a tarefa começa a rodar
                if t.get("status") == "queued":
                    fim = max(fim, time.time() + timeout + 120)
                elif t.get("status") == "running" and t.get("started_at"):
                    fim = float(t["started_at"]) + timeout + 120
            except (requests.ConnectionError, requests.Timeout, GatewayConnectionError, GatewayTimeoutError):
                pass                                       # Gateway reiniciando: a tarefa está no banco
            if time.time() > fim:
                raise GatewayError(f"tempo esgotado; a tarefa {tid} continua na fila (GET /v1/ai/tasks/{tid})")
            time.sleep(espera)
            espera = min(espera * 1.5, 1.0)

    # ---------- IA (sempre pela fila) ----------
    def generate(self, model: str, prompt: str, *, category: Optional[str] = None, title: str = "",
                 acao: Optional[str] = None, format: Optional[str] = None, options: Optional[dict] = None,
                 system: Optional[str] = None, client_ref: Optional[str] = None, timeout: float = 600,
                 images: Optional[list[str]] = None, funcao: Optional[str] = None) -> Any:
        """`title` diz o que é a chamada e `acao` o que a LLM vai fazer (julgar, escrever, resumir, traduzir,
        classificar, analisar, diagnosticar, narrar, dirigir, conversar, fazer_prova, jogar, vetorizar, pensar).
        Sem `acao`, o Gateway deduz pelo título/categoria. Os dois aparecem na animação da fila do painel."""
        body = {"model": model, "prompt": prompt, "category": category, "title": title, "acao": acao,
                "options": options or {}, "timeout": timeout, "client_ref": client_ref}
        if format:
            body["format"] = format
        if system:
            body["system"] = system
        if images:  # base64, para modelos de visão (ex.: qwen2.5vl)
            body["images"] = images
        if funcao:
            body["funcao"] = funcao
        d = self._ia("/v1/ai/generate", body, timeout)
        out = d.get("response", "")
        if format == "json":
            try:
                return json.loads(out)
            except ValueError:
                return {"raw_text": out}
        return out

    def chat(self, model: str, messages: list[dict], **kw) -> dict:
        d = self._ia("/v1/ai/chat", {"model": model, "messages": messages, **kw}, kw.get("timeout", 600))
        return d.get("message") or {}

    def embed(self, model: str, texts: list[str], **kw) -> list[list[float]]:
        return self._ia("/v1/ai/embed", {"model": model, "input": texts, **kw}, kw.get("timeout", 600)).get("embeddings", [])

    def transcribe(self, file_path: str, model: str = "whisper-large-v3-turbo", *, language: Optional[str] = None,
                   category: Optional[str] = None, title: str = "", client_ref: Optional[str] = None,
                   timeout: float = 1800) -> dict:
        """Áudio ou vídeo local → {"text", "language", "segments"} (Whisper local pela fila).
        O arquivo precisa estar dentro de whatsapp.file_roots e "whisper" em ai.providers."""
        return self._ia("/v1/ai/transcribe", {
            "file_path": os.path.abspath(file_path), "model": model, "language": language, "category": category,
            "title": title, "client_ref": client_ref, "timeout": timeout}, timeout)

    def external(self, provider: str, model: str, reason: str = "") -> "_ExternalUse":
        return _ExternalUse(self, provider, model, reason)

    # ---------- recursos do Mac (16 GB de RAM, SSD pequeno) ----------
    def reserva_modelo(self, model: str, motivo: str = "", ttl_s: float = 900) -> "_ReservaModelo":
        """Segura o modelo no disco enquanto o bloco roda (renova sozinho a cada ttl/2; prazo de até 15 min por vez).
        Para laços com intervalo sem tarefa na fila, ex.: escreve → roda na sandbox → corrige:

            with gw.reserva_modelo("qwen2.5-coder:7b", "investigador: experimento"):
                for tentativa in range(3): ...
        """
        return _ReservaModelo(self, model, motivo, ttl_s)

    def reserva_memoria(self, gb: float, label: str, ttl_s: float = 2400) -> "_ReservaMemoria":
        """Use em volta de QUALQUER trabalho pesado fora da fila (torch/MPS, lip-sync, render, Chrome headless,
        ffmpeg grande). A fila termina a tarefa atual, tira os modelos da RAM e não carrega modelo que não cabe
        até o bloco acabar. Sem isto o Mac trava (26/11/2026: Wav2Lip 11 GB + phi4 9 GB).

            with gw.reserva_memoria(12, "minha-app: render do vídeo"):
                renderizar()
        """
        return _ReservaMemoria(self, gb, label, ttl_s)

    def garantir_disco(self, gb: float, motivo: str = "") -> dict:
        """Vai gravar/baixar `gb` GB? O faxineiro do Gateway abre espaço antes (caches, Drive, modelos parados)."""
        return self._call("POST", "/v1/disk/ensure", {"gb": gb, "motivo": motivo}, timeout=900)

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

    # ---------- Jira ----------
    def jira_create(self, cards: list[dict], client_ref: Optional[str] = None, timeout: float = 960) -> dict:
        """Cria cards no Jira pelo Gateway (permissão em manifest.jira). Devolve {"chaves": [...], ...}.
        Card: {"ref": "E1"|None, "tipo": "Epic"|"Tarefa"|"Bug", "summary", "description", "parent", "labels"};
        "{E1}" em parent/description vira a chave do card de ref E1 criado antes no mesmo pedido."""
        return self._call("POST", "/v1/jira/issues", {"cards": cards, "client_ref": client_ref}, timeout=timeout)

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



class _ReservaModelo:
    """Se o Gateway não responder, segue sem reserva (o processo não para): no pior caso o modelo é baixado de novo."""

    def __init__(self, gw: "Gateway", model: str, motivo: str, ttl_s: float):
        self.gw, self.model, self.motivo, self.ttl_s, self.id = gw, model, motivo, min(ttl_s, 900), None
        self._parar = None

    def __enter__(self):
        import logging
        import threading
        try:
            r = self.gw._call("POST", "/v1/ai/models/reserva",
                              {"model": self.model, "motivo": self.motivo, "ttl_s": self.ttl_s}, timeout=15)
            self.id = r.get("id") if r.get("ok") else None
        except Exception as e:  # noqa: BLE001
            logging.getLogger("gateway_client").warning("reserva de modelo indisponível: %s", e)
        if self.id:
            self._parar = threading.Event()

            def renovar():
                while not self._parar.wait(self.ttl_s / 2):
                    try:
                        self.gw._call("POST", f"/v1/ai/models/reserva/{self.id}/renovar", {"ttl_s": self.ttl_s},
                                      timeout=15)
                    except Exception:  # noqa: BLE001
                        pass
            threading.Thread(target=renovar, daemon=True, name="reserva-modelo").start()
        return self

    def __exit__(self, *exc):
        if self._parar:
            self._parar.set()
        if self.id:
            try:
                self.gw._call("DELETE", f"/v1/ai/models/reserva/{self.id}", timeout=15)
            except Exception:  # noqa: BLE001
                pass   # expira sozinha pelo prazo
        return False


class _ReservaMemoria:
    """Se o Gateway não responder, segue sem reserva (o processo não para), mas avisa no log."""

    def __init__(self, gw: "Gateway", gb: float, label: str, ttl_s: float):
        self.gw, self.gb, self.label, self.ttl_s, self.id = gw, gb, label, ttl_s, None

    def __enter__(self):
        import logging
        try:
            r = self.gw._call("POST", "/v1/mem/lease", {"gb": self.gb, "label": self.label, "ttl_s": self.ttl_s},
                              timeout=1000)
            self.id = r.get("id") if r.get("ok") else None
            if not self.id:
                logging.getLogger("gateway_client").warning("reserva de memória recusada: %s", r.get("erro"))
        except Exception as e:  # noqa: BLE001
            logging.getLogger("gateway_client").warning("reserva de memória indisponível: %s", e)
        return self

    def __exit__(self, *exc):
        if self.id:
            try:
                self.gw._call("DELETE", f"/v1/mem/lease/{self.id}", timeout=15)
            except Exception:  # noqa: BLE001
                pass   # expira sozinha pelo ttl
        return False
