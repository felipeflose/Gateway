"""Leitura dos processos no banco e geração da foto de métricas por agente."""

import json
import logging
import time
from pathlib import Path

from . import db
from .processo_comuns import comuns
from .processo_evento import evento

try:
    from .processo_trabalho import trabalho
except ImportError:
    from math import ceil
    from statistics import median

    from .processo_comuns import MIN, ind, semana

    def trabalho(linhas, agora, limite_h=24.0):
        h = 3600.0
        s7 = semana(linhas, agora)
        abertos = [x for x in linhas if x["situacao"] == "aberto"]
        fechados = [x for x in s7 if x["situacao"] != "aberto"]
        vazao = 100.0 * len(fechados) / len(s7) if len(s7) >= MIN else None
        estoque = len(abertos) / (len(s7) / 7.0) if s7 else None
        idade = max([(agora - x["inicio"]) / h for x in abertos], default=0.0) if linhas else None
        tempos = sorted(
            (x["fim"] - x["inicio"]) / h
            for x in fechados
            if x["fim"] is not None and x["fim"] >= x["inicio"]
        )
        meio = p95 = None
        if len(tempos) >= MIN:
            meio = median(tempos)
            p95 = tempos[ceil(0.95 * len(tempos)) - 1]
        return [
            ind("vazao", "Saída sobre entrada em 7 dias", vazao, "%", 90.0),
            ind("estoque", "Dias de trabalho parado na fila", estoque, "dias", None, 2.0),
            ind("idade", "Idade do item mais velho em aberto", idade, "h", None, 4 * limite_h),
            ind("mediana", "Tempo de ponta a ponta (mediana)", meio, "h", None, limite_h),
            ind("p95", "Tempo de ponta a ponta (95%)", p95, "h", None, 4 * limite_h),
        ]


log = logging.getLogger("gateway.processo")
ARQUIVO = Path(__file__).resolve().parent.parent / "config" / "processos.json"
KV = "processo_foto"
JANELA_S = 15 * 86400


def catalogo():
    return json.loads(ARQUIVO.read_text(encoding="utf-8"))


def linhas(fonte, filtro, agora):
    filtro = dict(filtro)
    if fonte["status"] == "action":
        filtro["action"] = fonte["ok"] + fonte["ruim"]
    onde, valores = [], []
    for coluna, lista in filtro.items():
        onde.append(f"{coluna} IN ({','.join('?' * len(lista))})")
        valores.extend(lista)
    tempo = f"{fonte['inicio']} >= ?"
    valores.append(agora - JANELA_S)
    if fonte["aberto"]:
        tempo = f"({tempo} OR {fonte['status']} IN ({','.join('?' * len(fonte['aberto']))}))"
        valores.extend(fonte["aberto"])
    onde.append(tempo)
    sql = (
        f"SELECT {fonte['inicio']} AS inicio, {fonte['fim'] or 'NULL'} AS fim, "
        f"{fonte['status']} AS st, {fonte['alvo'] or 'NULL'} AS alvo "
        f"FROM {fonte['tabela']} WHERE {' AND '.join(onde)}"
    )
    resultado = []
    for r in db.query(sql, valores):
        st = str(r["st"]).lower()
        situacao = next((s for s in ("ok", "ruim", "aberto") if st in fonte[s]), "outro")
        resultado.append({
            "inicio": float(r["inicio"]),
            "fim": r["fim"] and float(r["fim"]),
            "situacao": situacao,
            "alvo": r["alvo"],
        })
    return resultado


def medir(agora):
    cat = catalogo()
    feitos = {}
    agentes = {}
    falhas = []
    for agente, processos in cat["agentes"].items():
        metricas = []
        for n, p in enumerate(processos, 1):
            chave = json.dumps([p["fonte"], p["filtro"]], sort_keys=True)
            if chave not in feitos:
                fonte = cat["fontes"][p["fonte"]]
                try:
                    dados = linhas(fonte, p["filtro"], agora)
                except Exception:
                    log.warning("processo sem leitura: %s", chave, exc_info=True)
                    dados = []
                    falhas.append(chave)
                resto = trabalho(dados, agora) if fonte["tipo"] == "trabalho" else evento(dados, agora)
                feitos[chave] = comuns(dados, agora, fonte["menos_e_bom"]) + resto
            for i in feitos[chave]:
                metricas.append({**i, "id": f"{agente}.{n:02d}.{i['id']}", "processo": p["nome"]})
        cores = [m["cor"] for m in metricas]
        verde = cores.count("verde")
        vermelho = cores.count("vermelho")
        nota = round(100.0 * verde / (verde + vermelho), 1) if verde + vermelho else None
        agentes[agente] = {
            "nota": nota,
            "verde": verde,
            "vermelho": vermelho,
            "cinza": cores.count("cinza"),
            "metricas": metricas,
        }
    return {"calculado_em": agora, "falhas": falhas, "agentes": agentes}


def rodar(agora=None):
    foto = medir(agora or time.time())
    db.kv_set(KV, foto)
    return foto


def estado():
    return db.kv_get(KV) or {"calculado_em": None, "agentes": {}}
