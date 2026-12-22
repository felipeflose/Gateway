"""Vigia do Mac (Quíron, 22/12/2026): lê a memória a cada 10 s, age antes do travamento e explica cada decisão.

Em 21/12 o swap chegou a 8,38 GB nove minutos antes da queda e o primeiro aviso "crítico" veio dois minutos depois.
Por isso a regra olha o swap e a velocidade dele, sem esperar o macOS dizer "crítico".
O que ele faz sozinho: frear a fila e soltar modelos. Nunca fecha programa, apaga arquivo nem reinicia o Mac.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
import time
from collections import deque

from . import audit, db, disco, macmem, quiron_memoria

log = logging.getLogger("gateway")

SWAP_PADRAO_GB, SWAP_MIN_GB, SWAP_MAX_GB = 6.0, 5.0, 6.5   # a análise do Claude só mexe dentro desta faixa
SUBIDA_GB, SUBIDA_JANELA_S = 2.0, 300
LIVRE_FOLGADO_GB = 3.0      # com isto livre, swap alto é sobra antiga, não perigo
LIVRE_MINIMO_GB = 1.0
LEITURA_S, EFEITO_S = 60, 90
PAUSA_AGIU_S, PAUSA_SEM_ACAO_S = 60, 600
GUARDA_DIAS = 30
PARADA_S = 180              # sem leitura por mais que isto = Mac (ou Gateway) parado
CHAVE_LIMITE = "quiron_vigia_swap_gb"
ACOES_CLAUDE = ("soltar_modelos", "ajustar_limite_swap", "nada")

PROGRAMAS = [("Ollama (IA)", r"ollama|llama-server"), ("Chrome", r"Google Chrome"), ("VS Code", r"Visual Studio Code"),
             ("Claude", r"claude"), ("agy", r"\bagy\b|antigravity"), ("Java", r"java|opensearch"),
             ("PostgreSQL", r"postgres"), ("Drive", r"Google Drive"), ("Python", r"python"), ("Node", r"\bnode\b")]

_serie: deque = deque(maxlen=60)
_estado = {"leitura": 0.0, "acao": 0.0, "pausa": 0.0}


def zerar() -> None:
    _serie.clear()
    _estado.update(leitura=0.0, acao=0.0, pausa=0.0)


def limite_swap() -> float:
    return min(SWAP_MAX_GB, max(SWAP_MIN_GB, float(db.kv_get(CHAVE_LIMITE) or SWAP_PADRAO_GB)))


# ---------------------------------------------------------------- medir
def somar_programas(texto_ps: str) -> dict:
    soma: dict[str, int] = {}
    for linha in texto_ps.splitlines():
        m = re.match(r"\s*(\d+)\s+(.*)", linha)
        if m:
            nome = next((n for n, p in PROGRAMAS if re.search(p, m[2], re.I)), "Sistema e outros")
            soma[nome] = soma.get(nome, 0) + int(m[1])
    return {k: round(v / 2**20, 2) for k, v in sorted(soma.items(), key=lambda x: -x[1])}


def _sh(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout
    except Exception:  # noqa: BLE001
        return ""


def _modelo_ativo(q) -> str | None:
    t = getattr(q, "_active", None)
    return getattr(t, "model", None)


def gravar_leitura(q, agora: float, mem: dict) -> None:
    modelo = _modelo_ativo(q)
    db.garantir_modelo(modelo)
    db.execute("INSERT OR IGNORE INTO memoria_leituras(ts, nivel, livre_gb, swap_gb, wired_gb, disco_gb, modelo, programas) "
               "VALUES(?,?,?,?,?,?,?,?)",
               (agora, mem["nivel"], mem["livre_gb"], mem["swap_gb"], mem["wired_gb"], disco.livre_gb(), modelo,
                json.dumps(somar_programas(_sh("ps", "-Ao", "rss=,command=")), ensure_ascii=False)))
    db.execute("DELETE FROM memoria_leituras WHERE ts<?", (agora - GUARDA_DIAS * 86400,))


# ---------------------------------------------------------------- decidir
def subida_swap(agora: float) -> float:
    recentes = [s for t, s in _serie if agora - t <= SUBIDA_JANELA_S]
    return round(recentes[-1] - min(recentes), 2) if recentes else 0.0


def avaliar(mem: dict, subida: float, limite: float) -> tuple[str, str] | None:
    """(regra, porquê em português) ou None. Só conta, sem efeito."""
    livre, swap = mem["livre_gb"], mem["swap_gb"]
    if livre < LIVRE_MINIMO_GB and mem["nivel"] >= macmem.AVISO:
        return "livre_no_fim", f"só {livre} GB livres (mínimo {LIVRE_MINIMO_GB}) e o macOS já avisa pressão"
    if swap >= limite and livre < LIVRE_FOLGADO_GB:
        return "swap_alto", f"swap em {swap} GB (limite {limite}) com só {livre} GB livres"
    if subida >= SUBIDA_GB and swap >= 4.5 and livre < LIVRE_FOLGADO_GB:
        return "swap_subindo", f"swap subiu {subida} GB em 5 min e está em {swap} GB"
    return None


def registrar(quem: str, regra: str, acao: str, porque: str, resultado: str, mem: dict, agora: float, ref=None) -> None:
    db.execute("INSERT INTO memoria_decisoes(ts, quem, regra, acao, porque, resultado, antes, ref) VALUES(?,?,?,?,?,?,?,?)",
               (agora, quem, regra, acao, porque[:600], resultado[:300],
                json.dumps({k: mem[k] for k in ("nivel", "livre_gb", "swap_gb", "wired_gb")}), ref))


def _aliviar(q) -> tuple[str, str, str | None]:
    ref = q.frear()
    if ref:
        quiron_memoria.AVISOS.clear()          # a regra antiga não puxa outro freio em cima deste
        audit.record("quiron", "freio_memoria", ref=ref)
        return "frear", "tarefa devolvida para a fila e modelo solto", ref
    n = q.aliviar_memoria()
    if n:
        return "soltar_modelos", f"{n} modelo(s) saíram da memória", None
    return "nada", "a fila não tinha o que soltar: a memória está com outros programas ou a tarefa já foi freada 2 vezes", None


def olhar(q, agora: float, mem: dict) -> bool:
    """Chamado a cada 10 s pelo guardião. True = agiu agora."""
    _serie.append((agora, mem["swap_gb"]))
    if agora - _estado["leitura"] >= LEITURA_S:
        _estado["leitura"] = agora
        try:
            gravar_leitura(q, agora, mem)
            medir_efeito(agora, mem)
        except Exception:  # noqa: BLE001 — medir nunca pode impedir o freio
            log.exception("leitura de memória do Quíron falhou")
    if agora - _estado["acao"] < _estado["pausa"]:
        return False
    motivo = avaliar(mem, subida_swap(agora), limite_swap())
    if not motivo:
        return False
    acao, resultado, ref = _aliviar(q)
    _estado.update(acao=agora, pausa=PAUSA_SEM_ACAO_S if acao == "nada" else PAUSA_AGIU_S)
    registrar("regra", motivo[0], acao, motivo[1], resultado, mem, agora, ref)
    return acao != "nada"


def medir_efeito(agora: float, mem: dict) -> None:
    """Uns 90 s depois de agir, mede de novo: a decisão ajudou?"""
    for d in db.query("SELECT id, antes FROM memoria_decisoes WHERE depois IS NULL AND ts<=?", (agora - EFEITO_S,)):
        a = json.loads(d["antes"])
        ajudou = mem["swap_gb"] <= a["swap_gb"] - 0.3 or mem["livre_gb"] >= a["livre_gb"] + 1.0
        db.execute("UPDATE memoria_decisoes SET depois=?, ajudou=? WHERE id=?",
                   (json.dumps({k: mem[k] for k in ("nivel", "livre_gb", "swap_gb", "wired_gb")}), int(ajudou), d["id"]))


# ---------------------------------------------------------------- explicar
def paradas(agora: float, dias: int = 7) -> list[dict]:
    ts = [r["ts"] for r in db.query("SELECT ts FROM memoria_leituras WHERE ts>? ORDER BY ts", (agora - dias * 86400,))] + [agora]
    return [{"de": a, "ate": b, "min": round((b - a) / 60, 1)} for a, b in zip(ts, ts[1:]) if b - a > PARADA_S]


def _energia() -> dict:
    a, g = _sh("pmset", "-g", "assertions"), _sh("pmset", "-g")
    m = re.search(r"autorestart\s+(\d)", g)
    return {"acordado": int(bool(re.search(r"PreventUserIdleSystemSleep\s+1", a))), "religa": int(m[1]) if m else 0}


def metricas(agora: float) -> list[dict]:
    e, par = _energia(), paradas(agora)
    ult = db.one("SELECT programas, disco_gb FROM memoria_leituras ORDER BY ts DESC LIMIT 1")
    prog = json.loads(ult["programas"]) if ult else {}
    fora = round(sum(v for k, v in prog.items() if k != "Ollama (IA)"), 2)
    ef = db.one("SELECT COUNT(*) AS n, COALESCE(SUM(ajudou),0) AS s FROM memoria_decisoes "
                "WHERE acao<>'nada' AND quem='regra' AND ajudou IS NOT NULL AND ts>?", (agora - 7 * 86400,))
    sem = db.one("SELECT COUNT(*) AS n FROM memoria_decisoes WHERE acao='nada' AND quem='regra' AND ts>?", (agora - 86400,))
    an = db.kv_get("quiron_vigia_analise") or {}
    linhas = [
        ("mac_acordado", "Mac impedido de dormir (1 = sim)", e["acordado"], ">=", 1, "Dormindo, tudo para por ~15 min de cada vez."),
        ("religa_apos_luz", "Mac religa sozinho após falta de luz (1 = sim)", e["religa"], ">=", 1, "Sem isto, uma queda de luz deixa tudo desligado."),
        ("minutos_parado_7d", "Minutos parado em 7 dias", round(sum(p["min"] for p in par), 1), "<=", 10, "Soma dos buracos sem leitura: queda, sono ou tela de senha."),
        ("maior_parada_7d_min", "Maior parada em 7 dias (min)", max((p["min"] for p in par), default=0), "<=", 5, "Mostra quanto demora para tudo voltar."),
        ("subida_swap_5min_gb", "Subida do swap em 5 min (GB)", subida_swap(agora), "<=", SUBIDA_GB, "Swap subindo rápido foi o sinal antes da queda de 21/12."),
        ("fora_da_ia_gb", "Memória dos programas fora da IA (GB)", fora, "<=", 5.0, "O que sobra para a IA depende disto."),
        ("disco_livre_gb", "Disco livre (GB)", round((ult or {}).get("disco_gb") or 0, 1), ">=", 15, "O swap mora no disco: sem espaço, o Mac trava."),
        ("acoes_que_ajudaram_pct", "Ações que aliviaram a memória em 7 dias (%)", round(100 * ef["s"] / ef["n"]) if ef["n"] else 100, ">=", 70, "Se cair, a regra está errada. Sem ação no período, conta 100."),
        ("alertas_sem_acao_24h", "Alertas sem nada a soltar em 24 h", sem["n"], "<=", 2, "A memória está com algo que o Quíron não pode fechar."),
        ("horas_sem_analise", "Horas desde a última análise do Claude", round((agora - an["quando"]) / 3600, 1) if an else 999, "<=", 8, "O segundo par de olhos está vivo?"),
    ]
    return [{"id": i, "nome": n, "valor": v, "meta": f"{s} {m}", "ok": v <= m if s == "<=" else v >= m, "porque": p}
            for i, n, v, s, m, p in linhas]


def dossie(agora: float) -> dict:
    leituras = db.query("SELECT ts, nivel, livre_gb, swap_gb, wired_gb, modelo FROM memoria_leituras WHERE ts>? ORDER BY ts",
                        (agora - 86400,))
    passo = max(1, len(leituras) // 144)
    ult = db.one("SELECT programas FROM memoria_leituras ORDER BY ts DESC LIMIT 1")
    decisoes = db.query("SELECT * FROM memoria_decisoes ORDER BY ts DESC LIMIT 60")
    for d in decisoes:
        d["antes"], d["depois"] = json.loads(d["antes"]), json.loads(d["depois"]) if d["depois"] else None
    return {"agora": agora, "memoria": macmem.estado(), "limite_swap_gb": limite_swap(),
            "metricas": quiron_memoria.metricas(agora) + metricas(agora), "programas_gb": json.loads(ult["programas"]) if ult else {},
            "leituras": leituras[::-1][::passo][::-1], "decisoes": decisoes, "paradas": paradas(agora),
            "analise": db.kv_get("quiron_vigia_analise")}


# ---------------------------------------------------------------- aplicar a análise do Claude
def aplicar_analise(q, analise: dict, agora: float) -> dict:
    """Só passam as ações da lista, dentro da faixa. O resto vira recomendação, sem efeito."""
    mem, feitas = macmem.estado(max_age_s=0), []
    for a in [x for x in (analise.get("acoes") or []) if isinstance(x, dict)][:3]:
        acao, porque = str(a.get("acao")), str(a.get("porque") or "sem motivo informado")
        if acao == "nada":
            continue
        if acao not in ACOES_CLAUDE:
            resultado = "recusada: fora da lista de ações permitidas"
        elif acao == "soltar_modelos":
            resultado = f"{q.aliviar_memoria()} modelo(s) saíram da memória"
        else:
            try:
                novo = round(min(SWAP_MAX_GB, max(SWAP_MIN_GB, float(a.get("valor")))), 1)
                antes = limite_swap()
                db.kv_set(CHAVE_LIMITE, novo)
                resultado = f"limite de swap: {antes} -> {novo} GB"
            except (TypeError, ValueError):
                resultado = "recusada: valor inválido"
        registrar("claude", "analise", acao[:60], porque, resultado, mem, agora)
        feitas.append({"acao": acao[:60], "resultado": resultado})
    guardada = {"quando": agora, "risco": str(analise.get("risco") or "?")[:10], "acoes": feitas,
                **{k: str(analise.get(k) or "")[:1200] for k in ("diagnostico", "causa", "recomendacao", "motivo", "modelo")},
                "fora": [m["id"] for m in quiron_memoria.metricas(agora) + metricas(agora) if not m["ok"] and m["id"] != "horas_sem_analise"]}
    db.kv_set("quiron_vigia_analise", guardada)
    db.kv_set("quiron_vigia_analises", ((db.kv_get("quiron_vigia_analises") or []) + [guardada])[-200:])
    audit.record("quiron", "analise_claude", kind=guardada["risco"])
    return guardada
