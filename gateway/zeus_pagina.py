"""Os dados da página do Zeus: medidas, decisões, liberações e o tabuleiro (Felipe, 24/12/2026).

Só leitura. O tabuleiro sai dos logs: cada card é uma peça, cada casa uma etapa da linha, cada lance um passo
registrado. O "lance esperado" é a casa seguinte; peça parada muito além do tempo de costume fica marcada.
"""
from __future__ import annotations

import logging
import os
import statistics
import time
from pathlib import Path

from . import db, zeus_codigo

log = logging.getLogger("gateway.zeus_pagina")
DIA = 86400.0
CASAS = ["Spec", "Card", "Código", "Testes", "Revisão", "Suíte", "Jano", "Prod"]
ETAPA = {"spec": 0, "card": 1, "coder": 2, "codigo": 2, "testes": 3, "revisao": 4, "revisor": 4, "lider": 4,
         "tech_lead": 4, "auditoria": 4, "suite": 5, "seguranca": 5, "pronto": 6}
FIM = {"aplicado": 7, "aprovado": 6}
QUEM = {"respostas": "pela skill", "felipe": "liberação do Felipe", "ninguem": "sem juiz"}


def _kv(chave, padrao):
    v = db.kv_get(chave)
    return padrao if v is None else v


def _ordens(desde: float) -> list[dict]:
    return db.query("SELECT ts, target, kind, status FROM audit_events WHERE module='zeus' AND action='ordem' "
                    "AND ts>? ORDER BY ts", (desde,))


def _pct(parte, todo):
    return round(100 * parte / todo, 1) if todo else 0


def _media(xs):
    return round(sum(xs) / len(xs), 1) if xs else 0


def _skill() -> dict:
    caminho = os.environ.get("ZEUS_RESPOSTAS", "~/.claude/skills/zeus-respostas/SKILL.md")
    r = {"linhas": 0, "SIM": 0, "NÃO": 0, "FELIPE": 0, "lei": 0, "código": 0, "Felipe": 0, "critério": 0,
         "agentes": set(), "horas": 0}
    if not caminho:
        return r
    from .zeus_respostas import LINHA
    try:
        p = Path(caminho).expanduser()
        texto = p.read_text(encoding="utf-8").splitlines()
        r["horas"] = round((time.time() - p.stat().st_mtime) / 3600, 1)
    except OSError:
        return r
    for linha in texto:
        m = LINHA.match(linha.strip())
        if not m:
            continue
        r["linhas"] += 1
        r[m[3]] += 1
        origem = linha.rsplit("|", 1)[-1].strip()
        if origem in r:
            r[origem] += 1
        r["agentes"].add(m[1])
    return r


def _grupos(agora: float) -> list[dict]:
    g: list[dict] = []

    def grupo(nome, icone, itens):
        g.append({"grupo": nome, "icone": icone,
                  "itens": [{"nome": n, "valor": v, "unidade": u, "explica": e} for n, v, u, e in itens]})

    o = _ordens(agora - DIA)
    ok = [x for x in o if x["status"] == "ok"]
    juizes = [x for x in o if x["kind"] not in QUEM]
    horas: dict[int, int] = {}
    for x in o:
        horas[int((agora - x["ts"]) // 3600)] = horas.get(int((agora - x["ts"]) // 3600), 0) + 1
    grupo("Autorizações (24 h)", "⚡", [
        ("Pedidos julgados", len(o), "", "tudo que perguntou ao Zeus"),
        ("Autorizados", len(ok), "", "seguiram"),
        ("Negados", len(o) - len(ok), "", "não seguiram"),
        ("Aprovação", _pct(len(ok), len(o)), "%", "autorizados sobre julgados"),
        ("Pela skill", sum(x["kind"] == "respostas" for x in o), "", "resposta pronta, sem gastar IA"),
        ("Sem gastar IA", _pct(sum(x["kind"] in QUEM for x in o), len(o)), "%", "skill, liberação ou Zeus desligado"),
        ("Pelos juízes", len(juizes), "", "precisou de modelo"),
        ("Negados pelos juízes", sum(x["status"] != "ok" for x in juizes), "", "onde pode estar barrando à toa"),
        ("Por liberação sua", sum(x["kind"] == "felipe" for x in o), "", "passou por causa do 'Zeus libera'"),
        ("Sem juiz no ar", sum(x["kind"] == "ninguem" and x["status"] != "ok" for x in o), "", "negado porque nenhum juiz respondeu"),
        ("Agentes distintos", len({x["target"] for x in o}), "", "quem perguntou"),
        ("Última hora", sum(x["ts"] > agora - 3600 for x in o), "", "ritmo de agora"),
        ("Média por hora", round(len(o) / 24, 1), "/h", "no dia"),
        ("Hora de pico", max(horas.values(), default=0), "/h", "o maior movimento"),
        ("Há quanto tempo o último", round(agora - o[-1]["ts"]) if o else 0, "s", "silêncio longo é suspeito"),
    ])

    s = _skill()
    grupo("Sabedoria (skill de respostas)", "📜", [
        ("Respostas prontas", s["linhas"], "", "perguntas que ele responde sem pensar"),
        ("Dizem SIM", s["SIM"], "", ""), ("Dizem NÃO", s["NÃO"], "", ""),
        ("Só o Felipe", s["FELIPE"], "", "o Zeus não decide essas"),
        ("Vindas de lei", s["lei"], "", "regra do CLAUDE.md"),
        ("Vindas do código", s["código"], "", "comportamento que já existe"),
        ("Ditas por você", s["Felipe"], "", ""),
        ("Critério do Claude", s["critério"], "", "vale conferir"),
        ("Agentes cobertos", len(s["agentes"]), "", "nomes e curingas"),
        ("Atualizada há", s["horas"], "h", "revisão diária às 7h"),
    ])

    libera = {a: t for a, t in _kv("zeus_liberados", {}).items() if t > agora}
    pedidos = db.query("SELECT status, kind FROM audit_events WHERE module='zeus' AND action='pedido_prioridade' AND ts>?",
                       (agora - DIA,))
    grupo("Poderes (liberação e prioridade)", "🗝️", [
        ("Liberações ativas", len(libera), "", ", ".join(libera) or "ninguém"),
        ("Pedidos de prioridade", len(pedidos), "", "nas últimas 24 h"),
        ("Prioridade dada", sum(p["status"] == "ok" for p in pedidos), "", "foram à frente"),
        ("Prioridade negada", sum(p["status"] != "ok" for p in pedidos), "", "as medidas não confirmaram"),
        ("Prioridades valendo", sum(1 for p in _kv("zeus_pedidos", {}).values() if p.get("ate", 0) > agora), "", "P-1 agora"),
    ])

    t = db.query("SELECT app, category, model, status, priority, created_at, started_at, duration_s, eval_count "
                 "FROM ai_tasks WHERE created_at>? OR status IN ('queued','running')", (agora - DIA,))
    esperas = sorted(x["started_at"] - x["created_at"] for x in t if x["started_at"])
    parados = [x for x in t if x["status"] == "queued"]
    fim = [x for x in t if x["status"] in ("completed", "failed")]
    grupo("Fila de IA (24 h)", "🌩️", [
        ("Tarefas", len(t), "", "tudo que passou pela fila"),
        ("Concluídas", sum(x["status"] == "completed" for x in t), "", ""),
        ("Falhas", sum(x["status"] == "failed" for x in t), "", ""),
        ("Canceladas", sum(x["status"] == "cancelled" for x in t), "", "inclui órfãs de reinício"),
        ("Taxa de sucesso", _pct(sum(x["status"] == "completed" for x in fim), len(fim)), "%", ""),
        ("Esperando agora", len(parados), "", ""),
        ("Rodando agora", sum(x["status"] == "running" for x in t), "", ""),
        ("Espera média", _media(esperas), "s", "até começar"),
        ("Espera p90", round(esperas[int(len(esperas) * 0.9)], 1) if esperas else 0, "s", "9 em 10 esperam menos"),
        ("Duração média", _media([x["duration_s"] for x in t if x["duration_s"]]), "s", "rodando"),
        ("Mais velha na fila", round(max((agora - x["created_at"] for x in parados), default=0)), "s", ""),
        ("Modelos usados", len({x["model"] for x in t}), "", ""),
        ("Apps atendidas", len({x["app"] for x in t}), "", ""),
        ("Tokens escritos", sum(x["eval_count"] or 0 for x in t), "", "o que os modelos geraram"),
        ("Em prioridade máxima", sum(x["priority"] == -1 and x["status"] == "queued" for x in t), "", "P-1 esperando"),
    ])

    ex = [e for e in _kv("sdlc_execucoes", []) if (e.get("inicio") or 0) > agora - DIA]
    dur = [e["fim"] - e["inicio"] for e in ex if e.get("fim") and e.get("inicio")]
    st = [e.get("status") for e in ex]
    grupo("Esteira (24 h)", "🏛️", [
        ("Rodadas de card", len(ex), "", ""), ("Aplicadas", st.count("aplicado"), "", "entraram"),
        ("Aprovadas", st.count("aprovado"), "", "esperando entrar"), ("Falharam no código", st.count("falhou"), "", ""),
        ("Caíram na suíte", st.count("falhou_suite"), "", ""), ("Caíram na segurança", st.count("falhou_seguranca"), "", ""),
        ("Aproveitamento", _pct(st.count("aplicado") + st.count("aprovado"), len(ex)), "%", "rodada que deu certo"),
        ("Voltas em média", _media([e.get("voltas") or 0 for e in ex]), "", "tentativas do modelo"),
        ("Duração média", _media(dur), "s", "por rodada"),
        ("Cards adiados", len(_kv("sdlc_adiados", {})), "", "esperando a vez"),
    ])

    dep = [d for d in _kv("sdlc_deploys", []) if (d.get("quando") or 0) > agora - 7 * DIA]
    ramos = db.query("SELECT action FROM audit_events WHERE module='jano' AND ts>?", (agora - DIA,))
    grupo("Entregas (Jano, 7 dias)", "🚪", [
        ("Entregas", len(dep), "", ""), ("Na produção", sum(d.get("status") == "aplicado" for d in dep), "", ""),
        ("Falharam", sum(d.get("status") == "falhou" for d in dep), "", ""),
        ("Desfeitas", sum(d.get("status") == "revertido" for d in dep), "", ""),
        ("Retrabalho", sum(bool(d.get("retrabalho")) for d in dep), "", ""),
        ("Tempo até entrar", _media([d["lead_time_s"] / 60 for d in dep if d.get("lead_time_s")]), "min", "média"),
        ("Ramos abertos hoje", sum(r["action"] == "ramo_aberto" for r in ramos), "", ""),
    ])

    c = zeus_codigo.resumo()
    grupo("O código que ele respira", "🧠", [
        ("Arquivos", c["arquivos"], "", "Gateway e esteira"), ("Linhas", c["linhas"], "", ""),
        ("Funções", c["funcoes"], "", ""), ("Classes", c["classes"], "", ""), ("Ifs", c["ifs"], "", "cada decisão do código"),
        ("Laços", c["lacos"], "", ""), ("Excepts", c["excepts"], "", "erros tratados"), ("Rotas", c["rotas"], "", "portas HTTP"),
        ("Testes", c["testes"], "", ""), ("Arquivos de teste", c["arquivos_teste"], "", ""),
        ("Funções sem docstring", c["sem_doc"], "", ""), ("TODOs", c["todos"], "", ""),
        ("Maior arquivo", c["maior_arquivo_linhas"], "linhas", c["maior_arquivo"]),
        ("Maior função", c["maior_funcao_linhas"], "linhas", c["maior_funcao"]),
    ])
    return g


def decisoes(agora: float, n: int = 60) -> list[dict]:
    """As últimas ordens, com o pedido e a justificativa. Ordem sem anotação (de antes) sai da auditoria, sem os dois."""
    anotadas = [x for x in _kv("zeus_ordens", []) if x.get("ts", 0) > agora - DIA]
    desde = anotadas[0]["ts"] - 2 if anotadas else agora
    velhas = [{"ts": x["ts"], "agente": x["target"], "quem": x["kind"], "aprova": x["status"] == "ok"}
              for x in _ordens(agora - DIA) if x["ts"] < desde]
    saida = []
    for x in reversed((velhas + anotadas)[-n:]):
        porque = x.get("porque") or "não registrada (decisão de antes desta mudança)"
        if x.get("regra"):
            porque = f"{porque} — regra: {x['regra']}"
        saida.append({"ts": x["ts"], "agente": x["agente"], "quem": QUEM.get(x["quem"], x["quem"]),
                      "aprova": x["aprova"], "pergunta": x.get("pergunta") or "", "porque": porque})
    return saida


def tabuleiro(agora: float, maximo: int = 8) -> dict:
    """Peças (cards), lances (passos dos logs, em ordem) e o que se espera de cada peça."""
    passos = sorted((p for p in _kv("sdlc_passos", []) if p.get("alvo") and p.get("quando")), key=lambda p: p["quando"])
    fins = {e.get("key"): e for e in sorted(_kv("sdlc_execucoes", []), key=lambda e: e.get("inicio") or 0)}
    cards: dict[str, list] = {}
    for p in passos:
        cards.setdefault(p["alvo"], []).append(p)
    tempos: dict[int, list] = {}
    for lista in cards.values():
        for a, b in zip(lista, lista[1:]):
            casa = ETAPA.get(a.get("etapa"))
            if casa is not None and 0 < b["quando"] - a["quando"] < 3600:
                tempos.setdefault(casa, []).append(b["quando"] - a["quando"])
    ultimos = sorted(cards.items(), key=lambda kv: -kv[1][-1]["quando"])[:maximo]
    pecas, lances = [], []
    for linha, (alvo, lista) in enumerate(ultimos):
        casa, falhou = 0, False
        for p in lista:
            etapa = p.get("etapa")
            para = ETAPA.get(etapa, casa)
            falhou = etapa == "falhou"
            lances.append({"ts": p["quando"], "peca": alvo, "de": casa, "para": para, "falhou": falhou,
                           "texto": (p.get("nota") or p.get("porque") or etapa or "")[:90], "modelo": p.get("modelo") or ""})
            casa = para
        ex = fins.get(alvo) or {}
        status = ex.get("status") or ""
        terminou = status in FIM and (ex.get("fim") or 0) >= lista[-1]["quando"] - 5
        if terminou:
            lances.append({"ts": ex["fim"], "peca": alvo, "de": casa, "para": FIM[status], "falhou": False,
                           "texto": status, "modelo": ex.get("modelo") or ""})
            casa, falhou = FIM[status], False
        esperado = round(statistics.median(tempos[casa])) if tempos.get(casa) else None
        parado = round(agora - lista[-1]["quando"])
        acabou = terminou or falhou
        pecas.append({"id": alvo, "app": lista[-1].get("app") or "", "linha": linha, "casa": casa, "falhou": falhou,
                      "feita": terminou and status == "aplicado", "proxima": None if acabou else min(casa + 1, 7),
                      "esperado_s": esperado, "parado_s": parado,
                      "atrasada": not acabou and parado > max(300, 2 * (esperado or 300))})
    lances = sorted(lances, key=lambda x: x["ts"])[-44:]      # as ordens são muitas: não podem afogar os passos
    for x in reversed(decisoes(agora, 14)):
        if x["ts"] > agora - 3600:
            lances.append({"zeus": True, **x})
    lances.sort(key=lambda x: x["ts"])
    return {"casas": CASAS, "pecas": pecas, "lances": lances}


def pagina(agora: float | None = None) -> dict:
    agora = time.time() if agora is None else agora
    grupos = _grupos(agora)
    return {"agora": agora, "metricas": grupos, "total_metricas": sum(len(g["itens"]) for g in grupos),
            "decisoes": decisoes(agora), "tabuleiro": tabuleiro(agora),
            "liberacoes": [{"agente": a, "resta_s": round(t - agora)}
                           for a, t in _kv("zeus_liberados", {}).items() if t > agora]}
