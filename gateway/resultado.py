"""Métricas de resultado: o que cada semideus entrega, quanto custa e o que acontece quando estoura a meta.

Família separada das 100 métricas de maturidade, que medem como o sistema está. Aqui cada métrica tem valor, janela,
meta e consequência. Todas são calculadas como função da hora `t`: a tendência é a mesma conta uma janela atrás.
Sem dado, a métrica diz por quê e fica cinza; nunca mostra número inventado.
Documentação: docs/METRICAS_RESULTADO.md.
"""
from __future__ import annotations

import json
import logging
import re
import statistics
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from . import atlas, audit, db, panteao, resultado_coleta as coleta, tartaro
from .resultado_coleta import D, H, SemLeitura, epoch, ler_app

log = logging.getLogger("gateway.resultado")

INTERVALO_S = 900
KV_FOTO = "resultado_foto"
FOTO_VALE_S = 1800
FOLGA_AMARELO = 1.5         # até 1,5x fora da meta é amarelo; além disso, vermelho
BLOQUEIO_VALE_S = 2 * H     # se a medição parar, o bloqueio cai sozinho: nada fica preso por esquecimento
TETO_DIAS = 365.0
JANELAS = {"24h": D, "7d": 7 * D, "30d": 30 * D}


@dataclass
class Med:
    """Uma medição. `valor` None com `estourou` = gastou e não entregou nada: não há divisão, mas há problema."""
    valor: float | None
    texto: str
    amostra: int = 0
    detalhe: str = ""
    estourou: bool = False
    segundo: tuple[float, float] | None = None      # (valor, meta) de uma segunda conta que também precisa caber


@dataclass(frozen=True)
class Metrica:
    id: str
    app: str
    nome: str
    janela: str
    meta: float
    sinal: str                      # "<=" ou ">="
    unidade: str
    consequencia: str               # tartaro | delegacao | bloqueio
    guardiao: str
    porque: str
    como: str
    medir: Callable[[float, float], Med] = field(repr=False)
    acao: str = ""                  # ação bloqueada

    @property
    def meta_texto(self) -> str:
        return f"{'até' if self.sinal == '<=' else 'no mínimo'} {num(self.meta)} {self.unidade}".strip()


# ---------------------------------------------------------------- formato e contas
def num(v: float, casas: int = 1) -> str:
    s = f"{v:,.{casas}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return s.removesuffix("," + "0" * casas) if casas else s


def tempo(horas: float) -> str:
    return f"{num(horas * 60, 0)} min" if horas < 1 else f"{num(horas)} h" if horas < 48 else f"{num(horas / 24)} dias"


def inclinacao(pontos: list[tuple[float, float]]) -> float:
    """Reta de mínimos quadrados: quanto o valor muda por segundo."""
    mt = sum(t for t, _ in pontos) / len(pontos)
    mv = sum(v for _, v in pontos) / len(pontos)
    base = sum((t - mt) ** 2 for t, _ in pontos)
    return sum((t - mt) * (v - mv) for t, v in pontos) / base if base else 0.0


def dias_restantes(pontos: list[tuple[float, float]], livre_gb: float, gasto_por_s: float) -> Med:
    por_dia = gasto_por_s * D
    if por_dia <= 0.001:
        return Med(TETO_DIAS, "sem data: não está enchendo", len(pontos), f"{num(livre_gb)} GB livres")
    dias = min(TETO_DIAS, livre_gb / por_dia)
    return Med(round(dias, 1), f"{num(dias)} dias", len(pontos), f"{num(livre_gb)} GB livres, gastando {num(por_dia, 2)} GB por dia")


def conferir_serie(pontos: list[tuple[float, float]], motivo: str) -> None:
    """Reta com menos de 2 dias de leitura é palpite."""
    horas = (pontos[-1][0] - pontos[0][0]) / H if len(pontos) > 1 else 0
    if horas < 48:
        raise SemLeitura(f"a projeção precisa de 2 dias de série e há {num(horas)} h ({motivo})")


def causa(r: dict[str, Any]) -> str:
    """Assinatura da causa raiz: sem números, códigos nem nome do modelo, o mesmo problema vira uma linha só."""
    txt = str(r.get("erro_bruto") or r.get("motivo") or "").lower()
    if r.get("modelo"):
        txt = txt.replace(str(r["modelo"]).lower(), "modelo")
    txt = re.sub(r"\b(?=[0-9a-f]*\d)[0-9a-f]{8,}\b|\d+(?:[.,]\d+)*", "#", txt)
    return f"{r.get('categoria_erro')}: {' '.join(txt.split())[:90]}"


# ---------------------------------------------------------------- leituras do Gateway
def tokens(dono: str | tuple[str, ...], t: float, jan: float) -> float:
    if not db.kv_get(coleta.KV_TOKENS):
        raise SemLeitura("tokens pagos: " + coleta.porque_falta("tokens"))
    donos = (dono,) if isinstance(dono, str) else dono
    soma = sum(v for d in donos for _, v in coleta.serie(f"tokens_pagos:{d}", t - jan, t))
    marcas = ",".join("?" * len(donos))
    fora = db.one(f"SELECT COALESCE(SUM(COALESCE(input_tokens,0)+COALESCE(output_tokens,0)),0) AS n FROM ai_usage "
                  f"WHERE app IN ({marcas}) AND ts>? AND ts<=?", (*donos, t - jan, t))
    return float(soma) + float(fora["n"])


def gpu_min(t: float, jan: float, *, app: str | None = None, categoria: str | None = None) -> float:
    """Minutos de modelo local. A NVIDIA roda fora do Mac e não ocupa a GPU daqui."""
    campo, alvo = ("category", categoria) if categoria else ("app", app)
    r = db.one(f"SELECT COALESCE(SUM(duration_s),0) AS s FROM ai_tasks WHERE {campo}=? AND finished_at>? AND finished_at<=? "
               "AND COALESCE(model,'') NOT LIKE 'nvidia/%' AND COALESCE(model,'') NOT LIKE 'claude/%' AND COALESCE(model,'') NOT LIKE 'agy/%'", (alvo, t - jan, t))
    return float(r["s"]) / 60


def custo(tk: float, minutos: float, entregas: int, um: str, meta_gpu: float) -> Med:
    """Tokens e minutos ficam separados: somar os dois exigiria um câmbio inventado. O pior dos dois manda na cor."""
    gasto = f"{num(tk, 0)} tokens pagos e {num(minutos, 0)} min de GPU"
    if entregas:
        a, b = tk / entregas, minutos / entregas
        return Med(round(a, 1), f"{num(a, 0)} tokens + {num(b)} min de GPU", entregas,
                   f"{gasto}; entregas ({um}): {entregas}; meta de GPU: até {num(meta_gpu)} min cada", segundo=(round(b, 1), meta_gpu))
    if tk or minutos:
        return Med(None, f"gastou, mas 0 {um}", 0, gasto, estourou=True)
    raise SemLeitura(f"nenhum gasto e 0 {um} no período")


def erros(t: float, jan: float, app: str | None = None) -> list[dict[str, Any]]:
    """Erros do Tártaro no período. Os avisos desta própria família ficam de fora, senão a métrica mede a si mesma."""
    return db.query("SELECT erro_bruto, motivo, modelo, categoria_erro, ocorrencias, criado_em, resolvido_em, delegacao_id, "
                    "contexto_json FROM tartaro_erros WHERE origem<>'resultado' AND atualizado_em>? AND atualizado_em<=?"
                    + (" AND app=?" if app else ""), (t - jan, t, *([app] if app else [])))


def por_causa(linhas: list[dict[str, Any]], t: float) -> list[dict[str, Any]]:
    """Agrupa por causa raiz, a mais repetida primeiro. Aberta = alguma ocorrência ainda sem correção na hora `t`."""
    grupos: dict[str, dict[str, Any]] = {}
    for r in linhas:
        g = grupos.setdefault(causa(r), {"causa": causa(r), "vezes": 0, "aberta": False, "dono": False})
        g["vezes"] += int(r["ocorrencias"] or 1)
        g["aberta"] |= not (r["resolvido_em"] and r["resolvido_em"] <= t)
        g["dono"] |= bool(r["delegacao_id"])
    return sorted(grupos.values(), key=lambda g: -g["vezes"])


def pct(parte: float, todo: float) -> float:
    return round(100 * parte / todo, 1)


# ---------------------------------------------------------------- falador (Orfeu)
def _runs() -> list[dict[str, Any]]:
    return ler_app("falador_db", "pipeline_runs", "SELECT item_id, status, finished_at FROM pipeline_runs WHERE kind='shorts'")


def _aprovados(t: float, jan: float) -> list[dict[str, Any]]:
    """Aprovado = o vídeo terminou a esteira. O 'APPROVED' do conselho não serve: hoje ele aprova vídeo que cai depois."""
    return [r for r in _runs() if r["status"] == "done" and t - jan < (epoch(r["finished_at"]) or 0) <= t]


def fal_custo(t, jan):
    return custo(tokens("falador", t, jan), gpu_min(t, jan, app="falador"), len(_aprovados(t, jan)), "vídeo aprovado", 60)


def fal_tempo(t, jan):
    visto = {r["item_id"]: epoch(r["first_seen"]) for r in
             ler_app("falador_db", "source_documents", "SELECT item_id, first_seen FROM source_documents WHERE item_id IS NOT NULL")}
    hs = [(epoch(r["finished_at"]) - visto[r["item_id"]]) / H for r in _aprovados(t, jan) if visto.get(r["item_id"])]
    hs = [h for h in hs if h >= 0]          # documento relido depois do vídeo pronto não mede fluxo
    if not hs:
        raise SemLeitura("nenhum vídeo aprovado no período")
    m = statistics.median(hs)
    return Med(round(m, 2), tempo(m), len(hs), f"mediana de {len(hs)} vídeos; o pior levou {tempo(max(hs))}")


def fal_retrabalho(t, jan):
    no = lambda v: t - jan < (epoch(v) or 0) <= t  # noqa: E731
    rot = [r for r in ler_app("falador_db", "script_attempts", "SELECT ts, outcome FROM script_attempts") if no(r["ts"])]
    cic = [r for r in ler_app("falador_db", "video_refinement_cycles",
                              "SELECT created_at, approved FROM video_refinement_cycles") if no(r["created_at"])]
    ruins = sum(r["outcome"] == "rejected" for r in rot), sum(not r["approved"] for r in cic)
    if not rot and not cic:
        raise SemLeitura("nenhum roteiro nem take no período")
    v = pct(sum(ruins), len(rot) + len(cic))
    return Med(v, f"{num(v)}%", len(rot) + len(cic), f"{ruins[0]} de {len(rot)} roteiros e {ruins[1]} de {len(cic)} takes rejeitados")


def fal_fila(t, jan):
    c = coleta.ultima("falador_fila_desde", t)
    if not c:
        raise SemLeitura(coleta.porque_falta("fila_falador"))
    if not c["valor"]:
        return Med(0, "fila vazia")
    h = (t - c["valor"]) / H
    return Med(round(h, 1), tempo(h), c["detalhe"]["esperando"], f"{c['detalhe']['esperando']} esperando; o mais velho: {c['detalhe']['mais_velho']}")


def _ssd(t: float, jan: float) -> list[tuple[float, float]]:
    """Espaço livre: a leitura por minuto do Talos e a foto do SSD que o Tártaro já guarda com cada erro."""
    p = [(r["ts"], r["gb"]) for r in db.query(
        "SELECT ts, disco_gb AS gb FROM memoria_leituras WHERE disco_gb IS NOT NULL AND ts>? AND ts<=? "
        "UNION ALL SELECT atualizado_em, ssd_livre_gb FROM tartaro_erros WHERE ssd_livre_gb IS NOT NULL AND atualizado_em>? "
        "AND atualizado_em<=?", (t - jan, t, t - jan, t))]
    # uma leitura por hora (mediana): senão a hora com mais erros pesaria mais na reta
    horas: dict[float, list[float]] = {}
    for ts, gb in p:
        horas.setdefault(ts // H * H, []).append(float(gb))
    return sorted((h, statistics.median(v)) for h, v in horas.items())


def fal_disco(t, jan):
    s, livre = coleta.serie("falador_renders_gb", t - jan, t), _ssd(t, jan)
    if not s or not livre:
        raise SemLeitura(coleta.porque_falta("renders"))
    conferir_serie(s, "a coleta de tamanho começou agora")
    r = dias_restantes(s, livre[-1][1], inclinacao(s))
    r.detalhe += f"; a pasta tem {num(s[-1][1])} GB"
    return r


# ---------------------------------------------------------------- investigador (Perseu)
def inv_custo(t, jan):
    """Achado = link investigado. Um link vira uns 6 cards: contar cards deixaria o custo 6 vezes menor do que é."""
    no = lambda v: t - jan < (epoch(v) or 0) <= t  # noqa: E731
    cards = {r["job_id"] for r in ler_app("investigador_db", "events", "SELECT job_id, ts FROM events WHERE etapa='jira_registrado'") if no(r["ts"])}
    follow = {r["job_id"] for r in ler_app("investigador_db", "jobs", "SELECT job_id, created_at FROM jobs WHERE source='seguimento'") if no(r["created_at"])}
    salvos = {r["job_id"] for r in ler_app("investigador_db", "biblioteca", "SELECT job_id, criado FROM biblioteca") if no(r["criado"])}
    r = custo(tokens("investigador", t, jan), gpu_min(t, jan, app="investigador"), len(cards | follow | salvos), "achado", 10)
    r.detalhe += f" ({len(cards)} viraram card, {len(follow)} follow, {len(salvos)} salvos)"
    return r


def inv_card_velho(t, jan):
    c = coleta.ultima("investigador_card_desde", t)
    if not c:
        raise SemLeitura(coleta.porque_falta("card_investigador"))
    if not c["valor"]:
        return Med(0, "nenhum card parado")
    d = (t - c["valor"]) / D
    return Med(round(d, 1), f"{num(d)} dias", 1, f"{c['detalhe']['card']} está em 'Tarefas pendentes' desde a criação")


def inv_links(t, jan):
    jobs = ler_app("investigador_db", "jobs", "SELECT job_id, url, status, created_at FROM jobs WHERE url IS NOT NULL AND url<>'' ORDER BY created_at")
    baixou_mal = {r["job_id"] for r in ler_app("investigador_db", "events", "SELECT job_id, detalhe FROM events WHERE etapa='erro'")
                  if json.loads(r["detalhe"] or "{}").get("erro") in ("download", "baixar")}
    vistos, total, mortos, repetidos = set(), 0, 0, 0
    for j in jobs:
        url = j["url"].split("?")[0].rstrip("/")
        if t - jan < j["created_at"] <= t:
            total += 1
            if url in vistos:
                repetidos += 1
            elif j["status"] == "erro" and j["job_id"] in baixou_mal:
                mortos += 1
        vistos.add(url)
    if not total:
        raise SemLeitura("nenhum link recebido no período")
    v = pct(mortos + repetidos, total)
    return Med(v, f"{num(v)}%", total, f"{mortos} sem download e {repetidos} repetidos em {total} links")


def inv_erros(t, jan):
    g = [x for x in por_causa(erros(t, jan, "investigador"), t) if x["vezes"] > 1 and x["aberta"] and not x["dono"]]
    if not g:
        return Med(0, "nenhum")
    return Med(len(g), f"{len(g)} causa(s) repetida(s) sem dono", sum(x["vezes"] for x in g), f"{g[0]['vezes']}x {g[0]['causa']}")


# ---------------------------------------------------------------- obsidian-graph (Dédalo)
def _vault(chave: str, t: float) -> dict[str, Any]:
    c = coleta.ultima(chave, t)
    if not c:
        raise SemLeitura(coleta.porque_falta("vault"))
    return c


def obs_orfas(t, jan):
    c = _vault("obsidian_orfas", t)["detalhe"]
    novas = sum(t - jan < n <= t for n in c["nasceram"])
    if not novas:
        raise SemLeitura(f"nenhuma nota nova no período (o vault tem {len(c['nasceram'])} notas, {len(c['orfas'])} sem link)")
    o = [x["nota"] for x in c["orfas"] if t - jan < x["nasceu"] <= t]
    return Med(len(o), f"{len(o)} de {novas} notas novas", novas, ", ".join(o[:3]))


def obs_quebrados(t, jan):
    c = _vault("obsidian_quebrados", t)
    if not c["valor"]:
        return Med(0, "nenhum link quebrado")
    v = c["detalhe"]["mais_velho"]
    d = (t - v["desde"]) / D
    return Med(round(d, 1), f"{int(c['valor'])} link(s); o mais velho há {num(d, 0)} dias ou mais", int(c["valor"]), f"[[{v['link']}]] em {v['nota']}")


def obs_fonte(t, jan):
    c = _vault("obsidian_fonte_pct", t)
    return Med(c["valor"], f"{num(c['valor'])}%", c["detalhe"]["total"], f"{c['detalhe']['com_fonte']} de {c['detalhe']['total']} notas citam a fonte")


def obs_duplicatas(t, jan):
    c = _vault("obsidian_duplicatas", t)
    p = c["detalhe"]["pares"]
    return Med(c["valor"], f"{int(c['valor'])} par(es)", c["detalhe"]["notas"], f"ex.: {p[0][0]} e {p[0][1]}" if p else "")


# ---------------------------------------------------------------- pilulas (Pégaso)
def _pilulas(t: float) -> list[dict[str, Any]]:
    """Mudanças de estado na ordem, com o estado anterior. Contrato: `pilula_eventos` da SPEC das Pílulas, seções 9.1 e 20.2."""
    linhas = ler_app("pilulas_db", "pilula_eventos", "SELECT * FROM pilula_eventos")
    ev = [{"id": r["pilula_id"], "estado": r.get("estado") or r.get("para"), "ts": epoch(r["quando"]),
           "motivo": str(r.get("motivo") or r.get("detalhe") or "sem motivo")} for r in linhas]
    ev = sorted((e for e in ev if e["ts"] <= t), key=lambda e: e["ts"])
    ultimo: dict[Any, str] = {}
    for e in ev:
        e["antes"] = ultimo.get(e["id"])
        ultimo[e["id"]] = e["estado"]
    return ev


def pil_custo(t, jan):
    n = len({e["id"] for e in _pilulas(t) if e["estado"] == "publicada" and e["ts"] > t - jan})
    return custo(tokens("pilulas", t, jan), gpu_min(t, jan, app="pilulas"), n, "pílula publicada", 45)


def pil_tempo(t, jan):
    pauta: dict[Any, float] = {}
    hs = []
    for e in _pilulas(t):
        if e["estado"] == "pautada":
            pauta.setdefault(e["id"], e["ts"])
        elif e["estado"] == "publicada" and e["ts"] > t - jan and e["id"] in pauta:
            hs.append((e["ts"] - pauta[e["id"]]) / H)
    if not hs:
        raise SemLeitura("nenhuma pílula publicada no período")
    m = statistics.median(hs)
    return Med(round(m, 1), tempo(m), len(hs), f"mediana de {len(hs)} pílulas")


def pil_reprovacao(t, jan):
    ev = [e for e in _pilulas(t) if e["ts"] > t - jan]
    ruim = [e for e in ev if e["estado"] in ("bloqueada", "reprovada") or (e["estado"] == "encomendada" and e["antes"] == "renderizada")]
    total = len(ruim) + sum(e["estado"] == "conferida" for e in ev)
    if not total:
        raise SemLeitura("nenhuma pílula avaliada no período")
    motivos: dict[str, int] = {}
    for e in ruim:
        motivos[e["motivo"]] = motivos.get(e["motivo"], 0) + 1
    v = pct(len(ruim), total)
    return Med(v, f"{num(v)}%", total, "; ".join(f"{n}x {m[:60]}" for m, n in sorted(motivos.items(), key=lambda x: -x[1])[:3]))


def pil_fila(t, jan):
    agora = {e["id"]: e for e in _pilulas(t)}
    if not agora:
        raise SemLeitura("nenhuma pílula produzida ainda")
    esp = [e["ts"] for e in agora.values() if e["estado"] == "aguardando_aprovacao"]
    if not esp:
        return Med(0, "nada esperando você")
    h = (t - min(esp)) / H
    return Med(round(h, 1), tempo(h), len(esp), f"{len(esp)} esperando a sua aprovação")


# ---------------------------------------------------------------- gateway (Quíron)
def gw_custo_card(t, jan):
    ok = db.one("SELECT COUNT(DISTINCT target) AS n FROM audit_events WHERE module='sdlc' AND action IN ('aprovado','aplicado') "
                "AND ts>? AND ts<=?", (t - jan, t))["n"]
    ruim = db.one("SELECT COUNT(DISTINCT target) AS n FROM audit_events WHERE module='sdlc' AND action='falhou' AND ts>? AND ts<=?",
                  (t - jan, t))["n"]
    r = custo(tokens("esteira", t, jan), gpu_min(t, jan, categoria="sdlc"), int(ok), "card aprovado", 60)
    r.detalhe += f"; {ruim} card(s) falharam no mesmo período"
    return r


def gw_delegacoes(t, jan):
    linhas = db.query("SELECT origem, criado_em FROM atlas_delegacoes WHERE criado_em<=? AND (concluido_em IS NULL OR concluido_em>?)", (t, t))
    if not linhas:
        return Med(0, "nenhuma pendente")
    donos: dict[str, list[float]] = {}
    for r in linhas:
        donos.setdefault(r["origem"], []).append((t - r["criado_em"]) / H)
    todas = [h for hs in donos.values() for h in hs]
    m = statistics.median(todas)
    piores = sorted(donos.items(), key=lambda x: -len(x[1]))[:5]
    return Med(round(m, 1), f"{tempo(m)} de mediana; a mais velha há {tempo(max(todas))}", len(todas),
               f"{len(todas)} pendentes: " + "; ".join(f"{o} {len(hs)} (mediana {tempo(statistics.median(hs))}, máx. {tempo(max(hs))})" for o, hs in piores))


def gw_repetidos(t, jan):
    g = por_causa(erros(t, jan), t)
    total = sum(x["vezes"] for x in g)
    if not total:
        raise SemLeitura("nenhum erro no período")
    rep = sum(x["vezes"] - 1 for x in g if x["aberta"])
    v = pct(rep, total)
    return Med(v, f"{num(v)}% é repetição", total, f"{num(total, 0)} ocorrências = {len(g)} causas. A maior: {g[0]['vezes']}x {g[0]['causa']}")


_ROBO = ("hércules", "iolau", "asclépio", "autocura")


def gw_recuperar(t, jan):
    """Só conta o que voltou sozinho: erro fechado por um agente e app que caiu e subiu sem ninguém ter mandado parar."""
    mins = []
    for r in db.query("SELECT criado_em, resolvido_em, contexto_json FROM tartaro_erros WHERE status='resolvido' AND origem<>'resultado' "
                      "AND resolvido_em>? AND resolvido_em<=?", (t - jan, t)):
        quem = str(json.loads(r["contexto_json"] or "{}").get("resolucao") or "").lower()
        if quem.startswith(_ROBO):
            mins.append((r["resolvido_em"] - r["criado_em"]) / 60)
    caiu: dict[str, float | None] = {}
    mandou: dict[str, float] = {}
    for r in db.query("SELECT app, action, ts FROM audit_events WHERE action IN ('app_down','app_up','app_stopped') AND ts>? AND ts<=? "
                      "ORDER BY ts", (t - jan, t)):
        if r["action"] == "app_stopped":
            mandou[r["app"]] = r["ts"]
        elif r["action"] == "app_down":
            caiu[r["app"]] = None if r["ts"] - mandou.get(r["app"], 0) < 300 else r["ts"]
        elif caiu.get(r["app"]):
            mins.append((r["ts"] - caiu.pop(r["app"])) / 60)
    if not mins:
        raise SemLeitura("nenhuma falha voltou ao normal sozinha no período")
    m = statistics.median(mins)
    return Med(round(m, 1), tempo(m / 60), len(mins), f"mediana de {len(mins)} recuperações sem você")


def gw_alertas(t, jan):
    """Alerta = delegação criada ou aviso do Talos. Virou ação = alguém atendeu; cópia consolidada e pedido parado não contam."""
    dele = db.query("SELECT status, resolucao, concluido_em FROM atlas_delegacoes WHERE criado_em>? AND criado_em<=?", (t - jan, t))
    talos = db.query("SELECT acao FROM memoria_decisoes WHERE quem='regra' AND ts>? AND ts<=?", (t - jan, t))
    total = len(dele) + len(talos)
    if not total:
        raise SemLeitura("nenhum alerta no período")
    copias = sum("duplicata" in str(r["resolucao"] or "").lower() for r in dele)
    agiu = sum(r["status"] == "em_andamento" or (r["status"] == "concluida" and (r["concluido_em"] or 0) <= t
               and "duplicata" not in str(r["resolucao"] or "").lower()) for r in dele) + sum(r["acao"] != "nada" for r in talos)
    v = pct(agiu, total)
    return Med(v, f"{num(v)}%", total, f"{agiu} de {total} alertas geraram ação; {copias} eram cópia de outro")


# ---------------------------------------------------------------- mac-mini (Talos)
def mac_ssd(t, jan):
    s = _ssd(t, jan)
    if not s:
        raise SemLeitura("nenhuma leitura do SSD no período")
    conferir_serie(s, "leituras do Talos e do Tártaro")
    return dias_restantes(s, s[-1][1], -inclinacao(s))


def mac_swap(t, jan):
    ls = [r["swap_gb"] for r in db.query("SELECT swap_gb FROM memoria_leituras WHERE ts>? AND ts<=?", (t - jan, t))]
    horas = len(ls) / 60                    # o Talos grava uma leitura por minuto
    if horas < jan / H / 2:
        raise SemLeitura(f"só há {num(horas)} h de leitura nas últimas {num(jan / H)} h; precisa de metade")
    v = pct(sum(x > 4 for x in ls), len(ls))
    return Med(v, f"{num(v)}% do tempo", len(ls), f"pico de {num(max(ls))} GB em {num(horas)} h medidas")


def mac_quedas(t, jan):
    religou = coleta.ultima("mac_religou", t)
    if not religou:                                 # antes da 1ª coleta, "0 quedas" seria chute: o macOS apaga relatório velho
        raise SemLeitura(coleta.porque_falta("quedas"))
    ls = db.query("SELECT ts, detalhe FROM resultado_coletas WHERE chave='mac_queda' AND ts>? AND ts<=? ORDER BY ts", (t - jan, t))
    quedas: list[dict[str, Any]] = []
    for r in ls:                                    # o mesmo travamento deixa vários relatórios em minutos: é um evento só
        c = json.loads(r["detalhe"])
        nome = f"{c['arquivo'].split('-')[0]}: {c['causa']}"
        if quedas and r["ts"] - quedas[-1]["ts"] < 600:
            quedas[-1]["nome"] += f" + {nome}"
        else:
            quedas.append({"ts": r["ts"], "nome": nome})
    nota = [f"{time.strftime('%d/%m %H:%M', time.localtime(q['ts']))} {q['nome']}" for q in reversed(quedas[-4:])]
    nota.append(f"o Mac ligou {int(religou['valor'])} vezes no período; sem relatório o macOS não diz se foi planejado, então não conto")
    return Med(len(quedas), f"{len(quedas)} em 30 dias", len(ls), "; ".join(nota))


def mac_backup(t, jan):
    """O backup só fica 'ok' depois que o `pg_restore --list` leu cada arquivo (gateway/backup.py)."""
    r = db.one("SELECT ts, kind FROM audit_events WHERE action='backup_postgres' AND status='ok' AND ts<=? ORDER BY ts DESC LIMIT 1", (t,))
    if not r:
        raise SemLeitura("nenhum backup conferido na auditoria")
    h = (t - r["ts"]) / H
    return Med(round(h, 1), tempo(h), 1, f"{r['kind']}, todos conferidos")


# ---------------------------------------------------------------- catálogo
_CUSTO = "tokens pagos ÷ entregas e minutos de GPU local ÷ entregas"
METRICAS: tuple[Metrica, ...] = (
    Metrica("fal_custo_video", "falador", "Custo por vídeo aprovado", "7d", 50_000, "<=", "tokens", "delegacao", "semideus",
            "O Falador queima limite; aqui está o preço de cada entrega.", _CUSTO, fal_custo),
    Metrica("fal_tempo_video", "falador", "Tempo PDF → vídeo aprovado", "30d", 24, "<=", "h", "tartaro", "semideus",
            "Se sobe, algo represou.", "mediana entre a chegada do documento e o fim da esteira", fal_tempo),
    Metrica("fal_retrabalho", "falador", "Taxa de retrabalho", "7d", 30, "<=", "%", "delegacao", "semideus",
            "Rejeição alta é custo escondido.", "roteiros e takes rejeitados ÷ total gerado", fal_retrabalho),
    Metrica("fal_fila", "falador", "Idade da fila de render", "24h", 48, "<=", "h", "tartaro", "semideus",
            "Fila velha é entrega morta.", "idade do documento mais velho esperando vídeo", fal_fila),
    Metrica("fal_disco", "falador", "Projeção de disco dos renders", "7d", 30, ">=", "dias", "delegacao", "hestia",
            "Foto não salva, projeção sim.", "espaço livre ÷ crescimento da pasta em 7 dias", fal_disco),

    Metrica("inv_custo_achado", "investigador", "Custo por achado aproveitado", "7d", 20_000, "<=", "tokens", "delegacao", "semideus",
            "Investigar muito e aproveitar pouco é desperdício.", _CUSTO, inv_custo),
    Metrica("inv_card_velho", "investigador", "Idade do card mais velho sem ação", "24h", 7, "<=", "dias", "delegacao", "odisseu",
            "Card velho é pedido seu esquecido.", "idade do card pendente mais antigo do épico", inv_card_velho),
    Metrica("inv_links_ruins", "investigador", "Taxa de link morto ou duplicado", "7d", 10, "<=", "%", "tartaro", "semideus",
            "Qualidade da coleta na fonte.", "links sem download ou repetidos ÷ recebidos", inv_links),
    Metrica("inv_erros_sem_dono", "investigador", "Erros repetidos sem dono", "7d", 0, "<=", "causas", "delegacao", "semideus",
            "Erro repetido 60 vezes é 1 problema, não 60.", "causas com 2 ou mais ocorrências, sem correção nem delegação", inv_erros),

    Metrica("obs_orfas", "obsidian-graph", "Notas órfãs novas", "7d", 2, "<=", "notas", "delegacao", "semideus",
            "Conhecimento que não conecta não vira contexto.", "notas criadas no período sem link de entrada nem saída", obs_orfas),
    Metrica("obs_links_quebrados", "obsidian-graph", "Links quebrados e idade deles", "24h", 14, "<=", "dias", "tartaro", "semideus",
            "Link quebrado velho é manutenção abandonada.", "idade do link quebrado mais velho", obs_quebrados),
    Metrica("obs_fonte", "obsidian-graph", "Cobertura de fonte", "24h", 80, ">=", "%", "delegacao", "semideus",
            "Nota sem fonte vira alucinação com carimbo.", "notas com fonte registrada ÷ total", obs_fonte),
    Metrica("obs_duplicatas", "obsidian-graph", "Duplicatas detectadas", "24h", 3, "<=", "pares", "delegacao", "semideus",
            "Duplicata dilui a busca e confunde os agentes.", "pares de notas com 80% ou mais do texto igual", obs_duplicatas),

    Metrica("pil_custo", "pilulas", "Custo por pílula publicada", "30d", 20_000, "<=", "tokens", "delegacao", "semideus",
            "Saber se a série se paga.", _CUSTO, pil_custo),
    Metrica("pil_tempo", "pilulas", "Tempo pauta → publicação", "30d", 72, "<=", "h", "tartaro", "semideus",
            "O ritmo da série é o produto.", "mediana entre a pauta aprovada e o post no ar", pil_tempo),
    Metrica("pil_reprovacao", "pilulas", "Taxa de reprovação no QA/compliance", "30d", 20, "<=", "%", "delegacao", "semideus",
            "Mostra onde o pipeline erra sempre igual.", "reprovadas ÷ avaliadas, por motivo", pil_reprovacao),
    Metrica("pil_fila_aprovacao", "pilulas", "Idade da fila de aprovação", "24h", 24, "<=", "h", "tartaro", "semideus",
            "Separa o gargalo da máquina do gargalo humano.", "idade da pílula mais velha esperando você", pil_fila),

    Metrica("gw_custo_card", "gateway", "Custo por card aprovado na esteira", "7d", 10_000, "<=", "tokens", "delegacao", "atlas",
            "Aprovação baixa com custo alto é o problema central.", _CUSTO, gw_custo_card),
    Metrica("gw_idade_delegacoes", "gateway", "Idade das delegações N2", "24h", 48, "<=", "h", "tartaro", "olimpo",
            "Pendentes é número, idade é diagnóstico.", "idade mediana e máxima das pendentes, por guardião", gw_delegacoes),
    Metrica("gw_erros_repetidos", "gateway", "Erros únicos vs repetidos no Tártaro", "24h", 50, "<=", "%", "delegacao", "nemesis",
            "Mede ruído contra problema real.", "ocorrências além da primeira, sem correção ÷ total", gw_repetidos),
    Metrica("gw_tempo_recuperar", "gateway", "Tempo até recuperar", "7d", 60, "<=", "min", "delegacao", "argos",
            "Separa autocura de enfeite.", "mediana entre a falha e a volta ao normal sem você", gw_recuperar),
    Metrica("gw_alerta_acionavel", "gateway", "Taxa de alerta acionável", "7d", 50, ">=", "%", "tartaro", "olimpo",
            "Alerta ignorado treina todo mundo a ignorar.", "alertas que geraram ação ÷ total", gw_alertas),

    Metrica("mac_dias_ssd", "mac-mini", "Dias até o SSD lotar", "7d", 14, ">=", "dias", "bloqueio", "hestia",
            "Boa parte dos erros nasce do SSD cheio.", "reta do espaço livre em 7 dias até zero", mac_ssd, acao="baixar_arma_nova"),
    Metrica("mac_swap", "mac-mini", "Pressão de memória sustentada", "24h", 20, "<=", "%", "delegacao", "cerbero",
            "Swap alto sempre é o Mac pedindo socorro.", "tempo com swap acima de 4 GB", mac_swap),
    Metrica("mac_quedas", "mac-mini", "Crashes e reinícios não planejados", "30d", 0, "<=", "quedas", "delegacao", "semideus",
            "Estabilidade é a fundação de todos.", "relatórios de pânico e travamento do macOS", mac_quedas),
    Metrica("mac_backup", "mac-mini", "Idade do último backup íntegro", "24h", 30, "<=", "h", "delegacao", "demeter",
            "Backup sem conferir é esperança.", "tempo desde o último backup conferido", mac_backup),
)
POR_ID = {m.id: m for m in METRICAS}


# ---------------------------------------------------------------- avaliar
def semaforo(m: Metrica, r: Med) -> str:
    if r.estourou:
        return "vermelho"

    def cor(v: float, meta: float, sinal: str) -> int:
        if v <= meta if sinal == "<=" else v >= meta:
            return 0
        perto = v <= meta * FOLGA_AMARELO if sinal == "<=" else v >= meta / FOLGA_AMARELO
        return 1 if perto else 2
    pior = max(cor(r.valor, m.meta, m.sinal), cor(*r.segundo, "<=") if r.segundo else 0)
    return ("verde", "amarelo", "vermelho")[pior]


def tendencia(m: Metrica, agora: Med, antes: Med | None) -> dict[str, Any]:
    if agora.valor is None or antes is None or antes.valor is None:
        return {"direcao": None, "melhorou": None, "anterior": None, "texto": "sem janela anterior para comparar"}
    dif = agora.valor - antes.valor
    if abs(dif) <= 0.02 * max(abs(antes.valor), abs(agora.valor)):
        direcao, melhorou = "estavel", None
    else:
        direcao, melhorou = ("subindo" if dif > 0 else "descendo"), (dif < 0) == (m.sinal == "<=")
    return {"direcao": direcao, "melhorou": melhorou, "anterior": antes.valor, "texto": f"era {num(antes.valor)} na janela anterior"}


def _medir(m: Metrica, t: float) -> tuple[Med | None, str | None]:
    try:
        return m.medir(t, JANELAS[m.janela]), None
    except SemLeitura as e:
        return None, str(e)
    except Exception as e:  # noqa: BLE001
        log.exception("métrica de resultado %s falhou", m.id)
        return None, f"erro ao calcular: {str(e)[:140]}"


def avaliar(m: Metrica, t: float) -> dict[str, Any]:
    r, motivo = _medir(m, t)
    base = {**{k: v for k, v in asdict_sem_funcao(m).items()}, "meta_texto": m.meta_texto}
    if r is None:
        return {**base, "estado": "sem_dados", "valor": None, "texto": "sem dados ainda", "motivo": motivo, "semaforo": None,
                "amostra": 0, "detalhe": "", "tendencia": {"direcao": None, "melhorou": None, "anterior": None, "texto": ""}}
    antes, _ = _medir(m, t - JANELAS[m.janela])
    return {**base, "estado": "ok", "valor": r.valor, "texto": r.texto, "motivo": None, "semaforo": semaforo(m, r),
            "amostra": r.amostra, "detalhe": r.detalhe, "tendencia": tendencia(m, r, antes)}


def asdict_sem_funcao(m: Metrica) -> dict[str, Any]:
    return {k: getattr(m, k) for k in m.__dataclass_fields__ if k != "medir"}


def medir_tudo(t: float | None = None) -> dict[str, Any]:
    t = t or time.time()
    linhas = [avaliar(m, t) for m in METRICAS]
    grupos = []
    for app in dict.fromkeys(m.app for m in METRICAS):
        from .semideuses import info_semideus
        info = info_semideus(app)
        grupos.append({"app": app, "nome": info.get("nome") or app, "icone": info.get("icone") or "", "metricas": [x for x in linhas if x["app"] == app]})
    conta = {c: sum(x["semaforo"] == c for x in linhas) for c in ("verde", "amarelo", "vermelho")}
    return {"calculado_em": t, "total": len(linhas), **conta, "sem_dados": sum(x["estado"] == "sem_dados" for x in linhas), "semideuses": grupos}


# ---------------------------------------------------------------- consequência
def _executar(m: Metrica, x: dict[str, Any]) -> dict[str, Any]:
    grave = x["semaforo"] == "vermelho"
    resumo = f"{m.nome}: {x['texto']} (meta: {m.meta_texto}). {x['detalhe']}".strip()
    if m.consequencia == "tartaro":
        r = tartaro.registrar_erro(origem="resultado", agente=m.guardiao, app=m.app, acao_origem=m.id, motivo=resumo,
                                   erro_bruto=f"métrica de resultado fora da meta: {m.nome}", categoria_erro="desconhecido",
                                   severidade="alta" if grave else "media", capturar_infra=False)
        return {"erro_id": r["erro_id"]}
    if m.consequencia == "delegacao":
        dia = time.strftime("%d/%m/%Y %H:%M")          # sem a data, uma delegação já concluída impediria a próxima
        r = atlas.criar_delegacao(alvo=f"resultado:{m.id}", titulo=f"{m.nome} fora da meta ({m.app}, {dia})",
                                  acao_pedida=f"Trazer '{m.nome}' de volta à meta ({m.meta_texto}). Hoje: {x['texto']}. {m.porque}",
                                  contexto=f"{resumo}\nComo calcula: {m.como}. Janela: {m.janela}.",
                                  prioridade="alta" if grave else "media", app=m.app, origem=m.guardiao)
        return {"delegacao_id": r["delegacao_id"]}
    return {}                                       # bloqueio: o episódio aberto é o próprio bloqueio (ver `bloqueado`)


def _voltou(ep: dict[str, Any]) -> None:
    if ep["erro_id"]:
        tartaro.resolver_erro(ep["erro_id"], "A métrica de resultado voltou à meta")
    if ep["delegacao_id"]:
        d = db.one("SELECT status FROM atlas_delegacoes WHERE delegacao_id=?", (ep["delegacao_id"],))
        if d and d["status"] == "pendente":
            atlas.atualizar_delegacao(ep["delegacao_id"], "concluida", "A métrica de resultado voltou à meta")


def aplicar(foto: dict[str, Any]) -> list[dict[str, Any]]:
    """Uma consequência por episódio: abre quando sai da meta, repete só se piorar para vermelho, fecha quando volta."""
    t, feitas = foto["calculado_em"], []
    for x in (x for g in foto["semideuses"] for x in g["metricas"]):
        m = POR_ID[x["id"]]
        ep = db.one("SELECT * FROM resultado_episodios WHERE metrica=? AND fechado_em IS NULL", (m.id,))
        if x["estado"] == "sem_dados":
            continue                                # não ler não prova que melhorou
        try:
            if x["semaforo"] == "verde":
                if ep:
                    _voltou(ep)
                    db.execute("UPDATE resultado_episodios SET fechado_em=?, visto_em=? WHERE episodio_id=?", (t, t, ep["episodio_id"]))
                    audit.record("resultado", "meta_recuperada", app=ep["app"], target=m.id, kind=m.consequencia)
                    feitas.append({"metrica": m.id, "acao": "recuperada"})
                continue
            piorou = ep and ep["semaforo"] == "amarelo" and x["semaforo"] == "vermelho"
            refs = _executar(m, x) if not ep or piorou else {}
            if ep:
                db.execute("UPDATE resultado_episodios SET semaforo=?, valor=?, texto=?, visto_em=?, erro_id=COALESCE(?, erro_id), "
                           "delegacao_id=COALESCE(?, delegacao_id) WHERE episodio_id=?",
                           ("vermelho" if piorou else ep["semaforo"], x["valor"], x["texto"], t, refs.get("erro_id"),
                            refs.get("delegacao_id"), ep["episodio_id"]))
            else:
                app = m.app if db.one("SELECT 1 AS n FROM apps WHERE name=?", (m.app,)) else None
                db.execute("INSERT INTO resultado_episodios(episodio_id, metrica, app, guardiao, consequencia, acao, semaforo, valor, texto, "
                           "erro_id, delegacao_id, aberto_em, visto_em) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (f"{m.id}:{int(t)}", m.id, app, m.guardiao, m.consequencia, m.acao or None, x["semaforo"], x["valor"],
                            x["texto"], refs.get("erro_id"), refs.get("delegacao_id"), t, t))
            if not ep or piorou:
                audit.record("resultado", "meta_estourada", app=m.app, target=m.id, kind=m.consequencia)
                feitas.append({"metrica": m.id, "acao": m.consequencia, **refs})
        except Exception:  # noqa: BLE001 — sem episódio gravado, a próxima ronda tenta de novo
            log.exception("consequência da métrica %s falhou", m.id)
    return feitas


def bloqueado(acao: str) -> str | None:
    """O motivo do bloqueio, ou None. Na dúvida, libera: medição parada ou banco fora do ar não podem travar ninguém."""
    try:
        r = db.one("SELECT metrica, texto FROM resultado_episodios WHERE consequencia='bloqueio' AND acao=? AND fechado_em IS NULL "
                   "AND visto_em>? LIMIT 1", (acao, time.time() - BLOQUEIO_VALE_S))
    except Exception:  # noqa: BLE001
        return None
    return f"{POR_ID[r['metrica']].nome}: {r['texto']}" if r and r["metrica"] in POR_ID else None


# ---------------------------------------------------------------- ronda e leitura
_trava = threading.Lock()
_worker: threading.Thread | None = None


def rodar(agora: float | None = None) -> dict[str, Any]:
    """Coleta, mede e aplica as consequências."""
    with _trava:
        coleta.coletar(agora)
        foto = medir_tudo(agora)
        foto["consequencias"] = aplicar(foto)
        db.kv_set(KV_FOTO, foto)
        return foto


def estado() -> dict[str, Any]:
    """O que o painel e a Íris leem: a última foto (ou uma conta nova, sem consequência) e os episódios abertos."""
    foto = db.kv_get(KV_FOTO)
    if not foto or time.time() - foto["calculado_em"] > FOTO_VALE_S:
        foto = medir_tudo()
    abertos = {e["metrica"]: e for e in db.query(
        "SELECT metrica, consequencia, acao, semaforo, guardiao, erro_id, delegacao_id, aberto_em FROM resultado_episodios WHERE fechado_em IS NULL")}
    for g in foto["semideuses"]:
        for x in g["metricas"]:
            x["episodio"] = abertos.get(x["id"])
    return {**foto, "coletores": db.kv_get(coleta.KV) or {}}


def _loop() -> None:
    time.sleep(60)
    while True:
        try:
            if panteao.ativo():
                rodar()
        except Exception:  # noqa: BLE001
            log.exception("ronda das métricas de resultado falhou")
        time.sleep(INTERVALO_S)


def start_worker() -> None:
    global _worker
    if not panteao.ativo() or (_worker is not None and _worker.is_alive()):
        return
    _worker = threading.Thread(target=_loop, name="gateway-resultado", daemon=True)
    _worker.start()
