"""⏳ Hórai: dona da janela (Felipe, 24/12/2026). Por enquanto só observa: mede e avisa quando a janela abre e fecha.

Dia: segunda a sexta, 06:30 às 18:30. Noite: 18:30 às 06:30 do dia seguinte. Fim de semana: sexta 18:30 a segunda 06:30.
"""
from __future__ import annotations

import logging
import subprocess
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from . import db, talos, whatsapp, zeus_ordem
from . import janela as subida     # aqui `janela` já é o período da Hórai

log = logging.getLogger("gateway.horai")

KV, KV_AVISOS, RONDA_S = "horai_janela", "horai_avisos", 60
RAIZ = Path(__file__).resolve().parents[1]
PERGUNTA = "avisar no grupo do Gateway a abertura e o fechamento de janela, só com contagens"
CATEGORIAS = ["sdlc", "investigador", "videos", "socrates", "hercules", "asclepio", "atlas", "odisseu", "general",
              "governanca_openmetadata"]
MODELOS = ["qwen3:1.7b", "qwen2.5-coder:1.5b", "qwen2.5-coder:7b", "qwen2.5-coder:14b", "granite4.1:8b", "phi4:14b",
           "qwen2.5vl:3b", "nomic-embed-text:latest", "claude/haiku"]
PERGUNTA_ALERTA = "avisar no grupo do Gateway hora com muita resposta e nenhuma entrega, só com contagens"
MUITAS, ENTRE_ALERTAS_S, KV_HORA = 50, 3 * 3600, "horai_alerta_hora"
# Trabalho que o Gateway faz para si mesmo (avaliar, testar, se vigiar), qualquer que seja o app anotado.
DE_SI = {"socrates", "hercules", "prometeu_arena", "ficha_tecnica", "zeus", "atlas", "cerbero", "odisseu", "asclepio"}
QUEM = {"apps": "Apps do Felipe", "esteira": "Esteira (cards)", "gateway": "Gateway cuidando de si"}
_cache: dict = {"t": 0.0, "v": None}
# Quantos cards CODADOS a esteira faz por partida em cada janela (Felipe, 29/12/2026); erro não conta.
CODADOS = {"Dia": 3, "Noite": 20, "Fim de semana": 20}


def de_quem(app, categoria) -> str:
    if categoria == "sdlc":
        return "esteira"
    return "gateway" if app == "gateway" or categoria in DE_SI else "apps"


def _agy_tentativas(ini: float, fim: float) -> list[dict]:
    """Tentativas da esteira feitas pelo `agy` no intervalo (fora de `ai_tasks`), sem duplicar kv + histórico."""
    import json
    por_id: dict[tuple, dict] = {}
    try:
        rows = db.query("SELECT dados FROM sdlc_historico WHERE tipo='tentativa' AND quando>=? AND quando<?", (ini, fim))
        hist = [json.loads(r["dados"]) for r in rows]
    except Exception:  # noqa: BLE001
        hist = []
    for fonte in (hist, db.kv_get("sdlc_partes") or []):
        for p in fonte:
            if not isinstance(p, dict) or not str(p.get("modelo") or "").startswith("agy/"):
                continue
            q = float(p.get("quando") or 0)
            if not (ini <= q < fim):
                continue
            por_id[(p.get("alvo") or "", p.get("parte"), p.get("volta"), round(q))] = p
    return list(por_id.values())


def totais(ini: float, fim: float) -> dict:
    """O total de um período. Vetores (embeddings) não contam como resposta."""
    r = {q: {"concluidas": 0, "canceladas": 0, "falhas": 0, "horas": 0.0} for q in QUEM}
    for t in db.query("SELECT app, category, model, status, duration_s FROM ai_tasks WHERE finished_at>=? AND finished_at<?", (ini, fim)):
        if "embed" in (t["model"] or ""):
            continue
        x = r[de_quem(t["app"], t["category"])]
        if t["status"] == "completed":
            x["concluidas"] += 1
            x["horas"] += (t["duration_s"] or 0) / 3600
        elif t["status"] == "cancelled":
            x["canceladas"] += 1
        elif t["status"] in ("error", "failed"):
            x["falhas"] += 1
    for p in _agy_tentativas(ini, fim):
        x = r["esteira"]
        if p.get("ok"):
            x["concluidas"] += 1
            x["horas"] += float(p.get("segundos") or 0) / 3600
        else:
            x["falhas"] += 1
    for x in r.values():
        x["horas"] = round(x["horas"], 2)
    temps = [x["temp_c"] for x in db.query("SELECT temp_c FROM memoria_leituras WHERE ts>=? AND ts<? AND temp_c IS NOT NULL", (ini, fim))]
    r["jano"] = sum(x["status"] == "promovido" and ini <= x.get("quando", 0) < fim for x in _jano())
    r.update(temp_media=_media(temps), temp_pico=max(temps) if temps else None, minutos_quentes=sum(v > talos.TEMP_MAX_C for v in temps))
    return r


def janelas(agora: float, quantas: int = 20) -> list[dict]:
    """Cada janela com o seu total, da atual para trás, até onde houver dado."""
    saida, quando = [], agora
    for _ in range(quantas):
        nome, ini, fim = janela(quando)
        t = totais(ini, min(fim, agora + 1))
        if saida and not (t["jano"] or t["temp_pico"] or any(t[q]["concluidas"] for q in QUEM)):
            break
        saida.append({"nome": nome, "ini": ini, "fim": fim, **t})
        quando = ini - 1
    return saida


PROVAS_SO_FORA_DO_DIA = True


def poupar(agora: float) -> str:
    """Motivo para não começar prova de modelo agora, ou "". De dia o Mac fica frio (Felipe, 29/12/2026)."""
    if PROVAS_SO_FORA_DO_DIA and janela(agora)[0] == "Dia":
        return "de dia o Mac fica frio; as provas voltam às 18:30"
    return ""


def janela(agora: float) -> tuple[str, float, float]:
    """(nome, início, fim) da janela em que `agora` cai."""
    d = datetime.fromtimestamp(agora)
    abre = d.replace(hour=6, minute=30, second=0, microsecond=0)
    fecha = d.replace(hour=18, minute=30, second=0, microsecond=0)
    if d.weekday() < 5 and abre <= d < fecha:
        return "Dia", abre.timestamp(), fecha.timestamp()
    ini = fecha if d >= fecha else fecha - timedelta(days=1)           # a última 18:30
    if ini.weekday() < 4:                                              # segunda a quinta: noite
        return "Noite", ini.timestamp(), (ini + timedelta(days=1)).replace(hour=6).timestamp()
    sexta = ini - timedelta(days=ini.weekday() - 4)
    return "Fim de semana", sexta.timestamp(), (sexta + timedelta(days=3)).replace(hour=6).timestamp()


def _media(v):
    return round(sum(v) / len(v), 1) if v else None


def _pct(v, p):
    return round(sorted(v)[min(len(v) - 1, int(len(v) * p / 100))], 1) if v else None


def _parte(n, total):
    return round(100 * n / total) if total else None


def _git(pasta: Path, ini: float, fim: float) -> str:
    try:
        return subprocess.run(["git", "-C", str(pasta), "log", f"--since=@{int(ini)}", f"--until=@{int(fim)}", "--no-merges",
                               "--numstat", "--format=@%H"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _jano() -> list[dict]:
    from . import jano
    import json
    try:
        return [json.loads(x) for x in (jano._pasta() / "historico.jsonl").read_text(encoding="utf-8").splitlines() if x]
    except (OSError, ValueError):
        return []


def metricas(ini: float, fim: float) -> list[dict]:
    """Tudo o que aconteceu entre `ini` e `fim`. Valor None = sem dado."""
    m: list[dict] = []

    def p(grupo, nome, valor):
        m.append({"id": f"{grupo}/{nome}", "grupo": grupo, "nome": nome, "valor": valor})

    T = db.query("SELECT app, category, model, status, priority, created_at, started_at, finished_at, duration_s, "
                 "prompt_chars, eval_count, prompt_eval_count FROM ai_tasks WHERE finished_at>=? AND finished_at<?", (ini, fim))
    ok = [t for t in T if t["status"] == "completed"]
    falha = [t for t in T if t["status"] in ("error", "failed")]
    dur = [t["duration_s"] for t in ok if t["duration_s"] is not None]
    esp = [t["started_at"] - t["created_at"] for t in T if t["started_at"] and t["created_at"]]
    saida, entrada = sum(t["eval_count"] or 0 for t in T), sum(t["prompt_eval_count"] or 0 for t in T)
    g = "IA: fila"
    for nome, valor in [
        ("Tarefas encerradas", len(T)), ("Concluídas", len(ok)), ("Falhas", len(falha)),
        ("Canceladas", sum(t["status"] == "cancelled" for t in T)), ("Falhas (%)", _parte(len(falha), len(T))),
        ("Apps atendidas", len({t["app"] for t in T})), ("Modelos usados", len({t["model"] for t in T if t["model"]})),
        ("Vetores (embeddings)", sum("embed" in (t["model"] or "") for t in ok)),
        ("Urgentes (prioridade 1 ou mais alta)", sum(t["priority"] is not None and t["priority"] <= 1 for t in T)),
        ("Duração média (s)", _media(dur)), ("Duração mediana (s)", _pct(dur, 50)), ("Duração p95 (s)", _pct(dur, 95)),
        ("Duração máxima (s)", round(max(dur), 1) if dur else None), ("Horas de modelo", round(sum(dur) / 3600, 2)),
        ("Espera média na fila (s)", _media(esp)), ("Espera p95 na fila (s)", _pct(esp, 95)),
        ("Espera máxima na fila (s)", round(max(esp), 1) if esp else None), ("Tokens gerados", saida), ("Tokens lidos", entrada),
        ("Caracteres enviados", sum(t["prompt_chars"] or 0 for t in T)),
        ("Tokens gerados por segundo", round(saida / sum(dur), 1) if sum(dur) else None),
    ]:
        p(g, nome, valor)
    for c in CATEGORIAS:
        x = [t for t in T if t["category"] == c]
        feitas = [t for t in x if t["status"] == "completed"]
        g = f"Frente: {c}"
        p(g, "Concluídas", len(feitas))
        p(g, "Falhas", sum(t["status"] in ("error", "failed") for t in x))
        p(g, "Horas de modelo", round(sum(t["duration_s"] or 0 for t in feitas) / 3600, 2))
        p(g, "Duração média (s)", _media([t["duration_s"] for t in feitas if t["duration_s"] is not None]))
        p(g, "Espera média (s)", _media([t["started_at"] - t["created_at"] for t in x if t["started_at"] and t["created_at"]]))

    L = db.query("SELECT ts, nivel, livre_gb, swap_gb, wired_gb, disco_gb, temp_c, modelo FROM memoria_leituras "
                 "WHERE ts>=? AND ts<? ORDER BY ts", (ini, fim))
    temps = [x["temp_c"] for x in L if x["temp_c"] is not None]
    for mod in MODELOS:
        feitas = [t for t in ok if t["model"] == mod]
        quente = [x["temp_c"] for x in L if x["modelo"] == mod and x["temp_c"] is not None]
        g = f"Modelo: {mod}"
        p(g, "Chamadas concluídas", len(feitas))
        p(g, "Horas", round(sum(t["duration_s"] or 0 for t in feitas) / 3600, 2))
        p(g, "Temperatura média (°C)", _media(quente))
        p(g, "Minutos acima de 85 °C", sum(v > talos.TEMP_MAX_C for v in quente))
    g = "Calor"
    for nome, valor in [
        ("Temperatura média (°C)", _media(temps)), ("Temperatura mediana (°C)", _pct(temps, 50)),
        ("Temperatura p95 (°C)", _pct(temps, 95)), ("Temperatura máxima (°C)", max(temps) if temps else None),
        ("Temperatura mínima (°C)", min(temps) if temps else None), ("Minutos acima de 85 °C", sum(v > 85 for v in temps)),
        ("Tempo acima de 85 °C (%)", _parte(sum(v > 85 for v in temps), len(temps))),
        ("Minutos acima de 90 °C", sum(v > 90 for v in temps)), ("Tempo até 65 °C (%)", _parte(sum(v <= 65 for v in temps), len(temps))),
    ]:
        p(g, nome, valor)
    col = lambda k: [x[k] for x in L if x[k] is not None]
    livre, swap, preso, disco = col("livre_gb"), col("swap_gb"), col("wired_gb"), col("disco_gb")
    buracos = [b["ts"] - a["ts"] for a, b in zip(L, L[1:]) if b["ts"] - a["ts"] > 300]
    g = "Memória e máquina"
    for nome, valor in [
        ("Memória livre média (GB)", _media(livre)), ("Memória livre mínima (GB)", round(min(livre), 2) if livre else None),
        ("Swap médio (GB)", _media(swap)), ("Swap máximo (GB)", round(max(swap), 2) if swap else None),
        ("Subida do swap na janela (GB)", round(swap[-1] - swap[0], 2) if swap else None),
        ("Memória presa média (GB)", _media(preso)), ("Disco livre mínimo (GB)", round(min(disco), 1) if disco else None),
        ("Minutos com pressão de memória", sum((x["nivel"] or 0) > 1 for x in L)), ("Leituras", len(L)),
        ("Paradas (mais de 5 min sem leitura)", len(buracos)), ("Minutos parado", round(sum(buracos) / 60, 1)),
    ]:
        p(g, nome, valor)
    D = db.query("SELECT quem, acao, ajudou FROM memoria_decisoes WHERE ts>=? AND ts<?", (ini, fim))
    g = "Decisões do Talos"
    p(g, "Decisões", len(D))
    p(g, "Com ação", sum(x["acao"] != "nada" for x in D))
    p(g, "Alertas sem nada a soltar", sum(x["acao"] == "nada" for x in D))
    p(g, "Ações que aliviaram", sum(bool(x["ajudou"]) for x in D))
    p(g, "Decisões do Claude", sum(x["quem"] == "claude" for x in D))

    J = [x for x in _jano() if ini <= x.get("quando", 0) < fim]
    g = "Entregas"
    p(g, "Promovidas pelo Jano", sum(x["status"] == "promovido" for x in J))
    p(g, "Revertidas pelo Jano", sum(x["status"] == "revertido" for x in J))
    p(g, "Recusadas pelo Jano (outros motivos)", sum(x["status"] not in ("promovido", "revertido") for x in J))
    p(g, "Promovidas (%)", _parte(sum(x["status"] == "promovido" for x in J), len(J)))
    for repo, pasta in (("Gateway", RAIZ), ("esteira", Path.home() / "sdlc")):
        linhas = _git(pasta, ini, fim).splitlines()
        num = [x.split("\t") for x in linhas if "\t" in x]
        p(g, f"Commits ({repo})", sum(x.startswith("@") for x in linhas))
        p(g, f"Arquivos mudados ({repo})", len({x[2] for x in num}))
        p(g, f"Linhas novas ({repo})", sum(int(x[0]) for x in num if x[0].isdigit()))
        p(g, f"Linhas removidas ({repo})", sum(int(x[1]) for x in num if x[1].isdigit()))

    t = totais(ini, fim)
    for q, nome in QUEM.items():
        for chave, rotulo in (("concluidas", "respostas"), ("canceladas", "canceladas"), ("falhas", "falhas"), ("horas", "horas de modelo")):
            p("Para quem foi o trabalho", f"{nome}: {rotulo}", t[q][chave])

    A = db.one("SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE status='error') AS erros, "
               "COUNT(*) FILTER (WHERE status='denied') AS negados, COUNT(*) FILTER (WHERE module='http') AS http, "
               "COUNT(*) FILTER (WHERE module='zeus' AND action='ordem') AS zeus, "
               "COUNT(*) FILTER (WHERE module='zeus' AND status='negado') AS zeus_nao, "
               "COUNT(*) FILTER (WHERE module='whatsapp') AS zap, COUNT(DISTINCT app) AS apps "
               "FROM audit_events WHERE ts>=? AND ts<?", (ini, fim)) or {}
    g = "Auditoria"
    for nome, chave in [("Eventos", "total"), ("Erros", "erros"), ("Acessos negados", "negados"), ("Chamadas HTTP", "http"),
                        ("Pedidos ao Zeus", "zeus"), ("Zeus negou", "zeus_nao"), ("Eventos de WhatsApp", "zap"),
                        ("Apps que apareceram", "apps")]:
        p(g, nome, A.get(chave) or 0)
    return m


def por_hora(ini: float, fim: float) -> list[dict]:
    """Entregas e temperatura, hora a hora, da mais nova para a mais antiga."""
    h = lambda t: int(t // 3600 * 3600)
    horas: dict[int, dict] = {}
    linha = lambda t: horas.setdefault(h(t), {"hora": h(t), "temps": [], "respostas": 0, "esteira": 0, "jano": 0})
    for x in db.query("SELECT ts, temp_c FROM memoria_leituras WHERE ts>=? AND ts<? AND temp_c IS NOT NULL", (ini, fim)):
        linha(x["ts"])["temps"].append(x["temp_c"])
    for t in db.query("SELECT finished_at, category, model FROM ai_tasks WHERE status='completed' AND finished_at>=? AND finished_at<?",
                      (ini, fim)):
        if "embed" not in (t["model"] or ""):
            x = linha(t["finished_at"])
            x["respostas"] += 1
            x["esteira"] += t["category"] == "sdlc"
    for p in _agy_tentativas(ini, fim):
        if p.get("ok"):
            x = linha(float(p["quando"]))
            x["respostas"] += 1
            x["esteira"] += 1
    for x in _jano():
        if ini <= x.get("quando", 0) < fim and x["status"] == "promovido":
            linha(x["quando"])["jano"] += 1
    saida = []
    for x in sorted(horas.values(), key=lambda x: -x["hora"]):
        t = x.pop("temps")
        saida.append({**x, "temp_media": _media(t), "temp_pico": max(t) if t else None})
    return saida


def _fila_jano():
    from . import jano
    return (jano.PROD / "data" / "jano" / "fila").glob("*.json")


def dossie(agora: float) -> dict:
    """A janela atual ao lado da anterior. Guardado por 30 s: a tela se redesenha sozinha."""
    if _cache["v"] and 0 <= agora - _cache["t"] < 30:
        return _cache["v"]
    nome, ini, fim = janela(agora)
    nome_a, ini_a, fim_a = janela(ini - 1)
    antes = {x["id"]: x["valor"] for x in metricas(ini_a, fim_a)}
    v = {"subidas": {**subida.agenda(agora), "esperando": sorted(p.stem for p in _fila_jano())},
         "atual": {"nome": nome, "ini": ini, "fim": fim}, "anterior": {"nome": nome_a, "ini": ini_a, "fim": fim_a},
         "metricas": [{**x, "anterior": antes.get(x["id"])} for x in metricas(ini, min(fim, agora + 1))],
         "janelas": janelas(agora), "por_hora": por_hora(agora - 48 * 3600, agora + 1), "avisos": (db.kv_get(KV_AVISOS) or [])[::-1]}
    _cache.update(t=agora, v=v)
    return v


def _quando(t: float) -> str:
    return datetime.fromtimestamp(t).strftime("%d/%m %H:%M")


def resumo(ini: float, fim: float) -> str:
    v = {x["id"]: x["valor"] for x in metricas(ini, fim)}
    n = lambda k: "sem dado" if v.get(k) is None else v[k]
    return "\n".join([
        "• Para quem: " + " · ".join(f"{nome} {n(f'Para quem foi o trabalho/{nome}: respostas')}" for nome in QUEM.values()),
        f"• Respostas de IA: {n('IA: fila/Concluídas')} concluídas, {n('IA: fila/Falhas')} falhas",
        f"• Vetores: {n('IA: fila/Vetores (embeddings)')} · chamadas da esteira: {n('Frente: sdlc/Concluídas')} · do Investigador: {n('Frente: investigador/Concluídas')}",
        f"• Entregas do Jano: {n('Entregas/Promovidas pelo Jano')} (revertidas: {n('Entregas/Revertidas pelo Jano')})",
        f"• Commits: {n('Entregas/Commits (Gateway)')} no Gateway, {n('Entregas/Commits (esteira)')} na esteira",
        f"• Temperatura média {n('Calor/Temperatura média (°C)')} °C, pico {n('Calor/Temperatura máxima (°C)')} °C",
    ])


def _avisar(agora: float, texto: str, chave: str, pergunta: str = PERGUNTA) -> bool:
    if not zeus_ordem.perguntar("horai", pergunta)["aprova"]:
        return False
    enviado = whatsapp.notify_admin(f"⏳ *Hórai*\n{texto}", key=chave)
    db.kv_set(KV_AVISOS, ((db.kv_get(KV_AVISOS) or []) + [{"ts": agora, "texto": texto, "enviado": bool(enviado)}])[-60:])
    return enviado


def ronda(agora: float) -> list[str]:
    """Se a janela virou, avisa que a anterior fechou e que a nova abriu. Devolve os avisos tentados."""
    nome, ini, fim = janela(agora)
    ult = db.kv_get(KV)
    if ult and ult["ini"] == ini:
        return []
    db.kv_set(KV, {"nome": nome, "ini": ini, "fim": fim})   # antes de avisar: reinício não repete a mensagem
    feitos = []
    if ult:
        _avisar(agora, f"Fechou a janela *{ult['nome']}* ({_quando(ult['ini'])} até {_quando(ult['fim'])}).\n"
                       f"{resumo(ult['ini'], ult['fim'])}", f"horai-fecha-{int(ult['ini'])}")
        feitos.append("fechou")
    _avisar(agora, f"Iniciou a janela *{nome}* ({_quando(ini)} até {_quando(fim)}). Por enquanto só observo e relato.",
            f"horai-abre-{int(ini)}")
    return feitos + ["abriu"]


def alerta_hora(agora: float) -> bool:
    """A hora que acabou teve muita resposta e nada entregue? Avisa, no máximo uma vez a cada 3 h."""
    ini = agora // 3600 * 3600 - 3600
    estado = db.kv_get(KV_HORA) or {}
    if estado.get("vista") == ini:
        return False
    db.kv_set(KV_HORA, {**estado, "vista": ini})
    t = totais(ini, ini + 3600)
    total = sum(t[q]["concluidas"] for q in QUEM)
    if total < MUITAS or t["jano"] or t["esteira"]["concluidas"] or agora - estado.get("avisou", 0) < ENTRE_ALERTAS_S:
        return False
    db.kv_set(KV_HORA, {"vista": ini, "avisou": agora})
    _avisar(agora, f"Entre {_quando(ini)} e {_quando(ini + 3600)}: {total} respostas de IA e *nenhuma entrega*.\n"
                   + "• Para quem: " + " · ".join(f"{nome} {t[q]['concluidas']}" for q, nome in QUEM.items()),
            f"horai-hora-{int(ini)}", PERGUNTA_ALERTA)
    return True


def _laco() -> None:
    while True:
        time.sleep(RONDA_S)
        try:
            ronda(time.time())
            alerta_hora(time.time())
        except Exception:  # noqa: BLE001
            log.warning("ronda da Hórai falhou", exc_info=True)


def start_worker() -> None:
    threading.Thread(target=_laco, daemon=True, name="gateway-horai").start()
