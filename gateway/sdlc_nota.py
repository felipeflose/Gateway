import datetime
import time
from . import db
from .sdlc_painel import _culpa

def pct(a, b):
    return round(100 * a / b) if b else None

def nota(partes, agora=None):
    agora = agora or time.time()
    recentes = [p for p in partes if p.get("quando", 0) >= agora - 7 * 86400]
    if not recentes:
        return {
            "valor": None,
            "pior": None,
            "amostra": 0,
            "confianca": "sem dados",
            "itens": [
                {"nome": "primeira_volta", "valor": None, "meta": ">= 80%", "nota": None, "ok": False},
                {"nome": "falhas_claude", "valor": None, "meta": "0", "nota": None, "ok": False},
                {"nome": "tempo_em_falha", "valor": None, "meta": "<= 20%", "nota": None, "ok": False},
                {"nome": "codigo_do_modelo", "valor": None, "meta": "100%", "nota": None, "ok": False},
            ]
        }
    
    primeira_volta = pct(len([p for p in recentes if p["ok"] and p["volta"] == 1]), len(recentes))
    falhas_claude = _culpa(recentes, "parte")[1]
    tempo_em_falha = pct(sum(p["segundos"] for p in recentes if not p["ok"]), sum(p["segundos"] for p in recentes))
    ok_ = [p for p in recentes if p["ok"]]
    codigo_do_modelo = pct(len([p for p in ok_ if not p.get("copiado")]), len(ok_))
    
    itens = [
        {"nome": "primeira_volta", "valor": primeira_volta, "meta": ">= 80%", "nota": primeira_volta / 10 if primeira_volta is not None else None, "ok": primeira_volta >= 80 if primeira_volta is not None else False},
        {"nome": "falhas_claude", "valor": falhas_claude, "por_100": pct(falhas_claude, len(recentes)), "meta": "0", "nota": max(0, 10 - 2 * falhas_claude) if falhas_claude is not None else None, "ok": falhas_claude == 0 if falhas_claude is not None else False},
        {"nome": "tempo_em_falha", "valor": tempo_em_falha, "meta": "<= 20%", "nota": round(10 - tempo_em_falha / 10, 1) if tempo_em_falha is not None else None, "ok": tempo_em_falha <= 20 if tempo_em_falha is not None else False},
        {"nome": "codigo_do_modelo", "valor": codigo_do_modelo, "meta": "100%", "nota": codigo_do_modelo / 10 if codigo_do_modelo is not None else None, "ok": codigo_do_modelo == 100 if codigo_do_modelo is not None else False},
    ]
    
    notas = [i["nota"] for i in itens if i["nota"] is not None]
    valor = round(sum(notas) / len(notas), 1) if notas else None
    
    ruins = [i for i in itens if not i["ok"] and i["nota"] is not None]
    pior = min(ruins, key=lambda i: i["nota"])["nome"] if ruins else None
    
    return {
        "valor": valor,
        "pior": pior,
        "amostra": len(recentes),
        "confianca": "alta" if len(recentes) >= 50 else "média" if len(recentes) >= 15 else "baixa",
        "itens": itens
    }

def guardar(metricas):
    nota = metricas["nota"]
    hoje = datetime.date.today().isoformat()
    hist = db.kv_get("sdlc_nota_hist", default=[])
    hist = [h for h in hist if h["dia"] != hoje]
    hist.append({"dia": hoje, "valor": nota["valor"], "pior": nota["pior"]})
    hist = hist[-90:]
    db.kv_set("sdlc_nota_hist", hist)
    return metricas
