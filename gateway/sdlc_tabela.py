def modelo_estilo(partes):
    from collections import defaultdict

    resultado = defaultdict(lambda: {"rodadas": 0, "ok": 0, "primeira_volta_ok": 0, "segundos": 0})

    for p in partes:
        chave = f"{p.get('modelo')} · {p.get('estilo', '?')}"
        resultado[chave]["rodadas"] += 1
        if p.get("ok"):
            resultado[chave]["ok"] += 1
            if p.get("volta") == 1:
                resultado[chave]["primeira_volta_ok"] += 1
        resultado[chave]["segundos"] += p.get("segundos", 0)

    for chave, valores in resultado.items():
        valores["ok_pct"] = round(100 * valores["ok"] / valores["rodadas"])
        valores["primeira_volta_pct"] = round(100 * valores["primeira_volta_ok"] / valores["rodadas"])
        valores["minutos"] = round(valores["segundos"] / 60, 1)

    return {chave: {k: v for k, v in valores.items() if k in ["rodadas", "ok_pct", "primeira_volta_pct", "minutos"]} for chave, valores in resultado.items()}
