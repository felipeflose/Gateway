"""Receptor de mensagens do Gateway (FastAPI). Rode: uvicorn webhook_fastapi:app --port 8010"""
import sqlite3
import threading

from fastapi import FastAPI, Header, HTTPException, Request

from gateway_client import Gateway

app = FastAPI()
gw = Gateway()
_db = sqlite3.connect("data/webhook_seen.db", check_same_thread=False)
_db.execute("CREATE TABLE IF NOT EXISTS seen (event_id TEXT PRIMARY KEY)")
_lock = threading.Lock()


def texto_de(msg: dict) -> str:
    m = msg or {}
    return m.get("conversation") or (m.get("extendedTextMessage") or {}).get("text") or \
        (m.get("videoMessage") or m.get("imageMessage") or m.get("documentMessage") or {}).get("caption") or ""


def processar(evento: dict) -> None:
    data = evento["data"]
    texto = texto_de(data["message"])
    # ... sua lógica aqui (IA sempre pela fila: gw.generate / gw.embed) ...
    if texto.strip().lower() == "ping":
        gw.send_text("pong", quoted_id=data["key"]["id"])


@app.post("/webhook/gateway")
async def webhook(request: Request, x_gateway_signature: str = Header(""), x_gateway_event_id: str = Header("")):
    body = await request.body()
    if not Gateway.verify_signature(body, x_gateway_signature):
        raise HTTPException(401, "assinatura inválida")            # 4xx: o Gateway não reenvia
    with _lock:
        try:
            _db.execute("INSERT INTO seen VALUES (?)", (x_gateway_event_id,))
            _db.commit()
        except sqlite3.IntegrityError:
            return {"ok": True, "duplicate": True}
    threading.Thread(target=processar, args=(await request.json(),), daemon=True).start()
    return {"ok": True}                                             # 2xx rápido
