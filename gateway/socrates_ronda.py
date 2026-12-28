"""A ronda do Sócrates: percorre todas as métricas guardadas em lotes, sem abrir card nem delegação."""
import json

from . import db

FINAIS = {
    "bad": "Você sabia e deixou, ou nem olhou?",
    "warn": "Quase bom é bom para quem?",
    "ok": "Está verde: quem conferiu, além de você?",
}
ORDEM = {"bad": 0, "warn": 1}
TABELAS = (
    ("agente_maturidade", "agente"),
    ("semideus_maturidade", "app"),
    ("tartaro_maturidade", "escopo"),
)


def todas():
    itens = []
    for tabela, coluna in TABELAS:
        for linha in db.query(f"SELECT {coluna} AS dono, metricas_json FROM {tabela}"):
            dono = "tartaro" if tabela == "tartaro_maturidade" else linha["dono"]
            for m in json.loads(linha["metricas_json"] or "[]"):
                itens.append((dono, m))
    return sorted(itens, key=lambda x: (ORDEM.get(x[1]["status"], 2), x[0], x[1]["codigo"]))


def pergunta(dono, m):
    return f"{dono}, {m['codigo']} ({m['nome']}) está em {m['valor']} e a meta é {m['meta']}. {FINAIS.get(m['status'], FINAIS['ok'])}"


def passo(agora, quantas=60):
    antes = db.kv_get("socrates_ronda") or {}
    lista = todas()
    ini = antes.get("cursor", 0)
    if ini >= len(lista):
        ini = 0
    lote = lista[ini:ini + quantas]
    fim = ini + len(lote)
    acabou = fim >= len(lista)
    r = {
        "ts": agora,
        "total": len(lista),
        "fora": sum(1 for _, m in lista if m["status"] != "ok"),
        "cursor": 0 if acabou else fim,
        "voltas": antes.get("voltas", 0) + (1 if acabou and lista else 0),
        "perguntas": [
            {"dono": d, "codigo": m["codigo"], "status": m["status"], "pergunta": pergunta(d, m)}
            for d, m in lote
        ],
    }
    db.kv_set("socrates_ronda", r)
    return r
