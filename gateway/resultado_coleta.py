"""Coleta das métricas de resultado: só o que nenhuma tabela guardava ainda.

Cada coletor grava número medido em `resultado_coletas` (chave, hora, valor). Falhou, não grava nada: a métrica mostra
"sem dados ainda" em vez de um valor inventado. O que já existe em tabela é lido direto por `resultado.py`.
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import threading
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import db, quiron_memoria
from .maturidade.base import PgAppReader

log = logging.getLogger("gateway.resultado")

H, D = 3600.0, 86400.0
KV = "resultado_coleta"                 # {coletor: {em, ok, erro}}
KV_TOKENS = "resultado_tokens_ate"      # até que hora (epoch) os tokens do Claude já foram somados
GUARDA_DIAS = 90
RETROATIVO_DIAS = 30                    # as conversas do Claude já estão no banco: a série nasce com 30 dias
SIMILAR = 0.8                           # quase cópia: 4 de cada 5 trechos iguais
FALADOR = Path.home() / "Falador"
VAULT = Path(os.environ.get("FLOSE_VAULT_PATH", str(Path.home() / "obsidian_graph_app" / "vault_temp")))


class SemLeitura(Exception):
    """A fonte não existe ou não respondeu. O texto vai para a tela."""


# ---------------------------------------------------------------- apoio
def ler_app(banco: str, tabela: str, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    """Lê (só leitura) o banco de uma app."""
    with PgAppReader(banco) as pg:
        if not pg.conectado:
            raise SemLeitura(f"sem conexão com {banco}")
        if not pg.table_exists(tabela):
            raise SemLeitura(f"a tabela {tabela} ainda não existe em {banco}")
        try:
            return pg.rows(sql, params)
        except Exception as e:  # noqa: BLE001
            raise SemLeitura(f"{banco}.{tabela}: {str(e).splitlines()[0][:120]}") from e


def epoch(v: Any) -> float | None:
    """datetime, texto ISO ou número → segundos. Data sem fuso é hora do Mac."""
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.timestamp()
    try:
        return float(v)
    except (TypeError, ValueError):
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()


def guardar(chave: str, ts: float, valor: float, detalhe: Any = None) -> None:
    db.execute("INSERT OR REPLACE INTO resultado_coletas(chave, ts, valor, detalhe) VALUES(?,?,?,?)",
               (chave, ts, float(valor), None if detalhe is None else json.dumps(detalhe, ensure_ascii=False)))


def ultima(chave: str, t: float) -> dict[str, Any] | None:
    """A última leitura até a hora `t`, com o detalhe já aberto."""
    r = db.one("SELECT ts, valor, detalhe FROM resultado_coletas WHERE chave=? AND ts<=? ORDER BY ts DESC LIMIT 1", (chave, t))
    return {**r, "detalhe": json.loads(r["detalhe"]) if r["detalhe"] else None} if r else None


def serie(chave: str, de: float, ate: float) -> list[tuple[float, float]]:
    return [(r["ts"], r["valor"]) for r in
            db.query("SELECT ts, valor FROM resultado_coletas WHERE chave=? AND ts>? AND ts<=? ORDER BY ts", (chave, de, ate))]


def com_prazo(fn: Callable[[], Any], prazo_s: float = 25.0) -> Any:
    """Pasta do Google Drive pode travar a leitura: passou do prazo, desiste e tenta na próxima ronda."""
    saida: dict[str, Any] = {}

    def rodar():
        try:
            saida["v"] = fn()
        except Exception as e:  # noqa: BLE001
            saida["e"] = e
    t = threading.Thread(target=rodar, daemon=True)
    t.start()
    t.join(prazo_s)
    if t.is_alive():
        raise SemLeitura("a pasta não respondeu a tempo")
    if "e" in saida:
        raise saida["e"]
    return saida["v"]


# ---------------------------------------------------------------- tokens pagos (assinatura do Claude)
def dono_do_projeto(projeto: str) -> str | None:
    """A pasta onde o Claude rodou diz quem gastou. Sem dono claro, não entra na conta de ninguém."""
    p = projeto or ""
    if "-Gateway-data-claude-jira" in p or "--sdlc-" in p:
        return "esteira"
    for trecho, dono in (("-Falador", "falador"), ("-Investigador", "investigador"), ("-Claude-Code-Instagram", "pilulas"),
                         ("-obsidian-graph-app", "obsidian-graph"), ("-Gateway", "gateway"), ("--hercules-", "gateway")):
        if trecho in p:
            return dono
    return None


def somar_tokens(linhas: list[dict[str, Any]], vistos: set | None = None) -> dict[tuple[str, float], int]:
    """{(dono, hora): tokens}. A mesma resposta ocupa várias linhas no arquivo: conta uma vez, pelo maior valor.

    Conta entrada nova, gravação de cache e saída. Releitura de cache fica fora: é quase de graça e esconderia o resto.
    """
    vistos = set() if vistos is None else vistos
    por_msg: dict[str, tuple[str, float, int]] = {}
    for r in linhas:
        dono = dono_do_projeto(r["projeto"])
        try:
            msg = json.loads(r["bruto"]).get("message") or {}
            quando = epoch(r["ts"])
        except (ValueError, AttributeError):
            continue
        uso, mid = msg.get("usage") or {}, msg.get("id")
        if not (dono and uso and mid and quando) or mid in vistos:
            continue
        n = sum(int(uso.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "output_tokens"))
        antes = por_msg.get(mid)
        por_msg[mid] = (dono, antes[1] if antes else quando // H * H, max(n, antes[2] if antes else 0))
    vistos.update(por_msg)
    soma: dict[tuple[str, float], int] = {}
    for dono, hora, n in por_msg.values():
        soma[(dono, hora)] = soma.get((dono, hora), 0) + n
    return soma


def coletar_tokens(agora: float) -> None:
    """Lê as conversas em páginas de um dia. Refaz sempre as 2 últimas horas, que ainda podiam estar incompletas."""
    ini = float(db.kv_get(KV_TOKENS) or agora - RETROATIVO_DIAS * D)
    ini = max(ini - 2 * H, agora - RETROATIVO_DIAS * D) // H * H
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")  # noqa: E731
    vistos: set = set()
    while ini <= agora:
        fim = ini + D
        linhas = db.query("SELECT projeto, ts, bruto FROM claude_conversas WHERE tipo='assistant' AND ts>=? AND ts<? ORDER BY ts",
                          (iso(ini), iso(fim)))
        for (dono, hora), n in somar_tokens(linhas, vistos).items():
            guardar(f"tokens_pagos:{dono}", hora, n)
        db.kv_set(KV_TOKENS, min(fim, agora))
        ini = fim


# ---------------------------------------------------------------- Falador
def coletar_fila_falador(agora: float) -> None:
    """Documento na pasta de novidades que ainda não virou vídeo nem foi descartado (a mesma regra do painel do Falador)."""
    feitos = {unicodedata.normalize("NFC", str(r["filename"])) for r in
              ler_app("falador_db", "processed_news_ledger", "SELECT filename FROM processed_news_ledger")}
    raizes = sorted((Path.home() / "Library/CloudStorage").glob("GoogleDrive-*/Meu Drive/MBA/Novidades de IA"))
    if not raizes:
        raise SemLeitura("a pasta de novidades do Falador não foi encontrada no Drive")

    def varrer():
        achados = []
        for base, dirs, nomes in os.walk(raizes[0]):
            dirs[:] = [d for d in dirs if not d.startswith((".", "~$"))]
            for n in nomes:
                p = Path(base) / n
                rel = unicodedata.normalize("NFC", str(p.relative_to(raizes[0])))
                if n.lower().endswith((".pdf", ".html", ".htm")) and not n.startswith((".", "~$")) and rel not in feitos:
                    st = p.stat()
                    achados.append((getattr(st, "st_birthtime", st.st_mtime), rel))
        return achados
    espera = sorted(com_prazo(varrer))
    guardar("falador_fila_desde", agora, espera[0][0] if espera else 0,
            {"esperando": len(espera), "mais_velho": espera[0][1] if espera else None})


def coletar_renders(agora: float) -> None:
    """Tamanho no SSD das pastas onde o Falador grava áudio, avatar e vídeo. Banco e backup ficam de fora."""
    pastas = [str(p) for p in (FALADOR / "data", FALADOR / "remotion" / "public") if p.is_dir()]
    if not pastas:
        raise SemLeitura("a pasta de renders do Falador não existe")
    r = subprocess.run(["du", "-sk", "-I", "*.db*", "-I", "chromadb", "-I", "backups", *pastas],
                       capture_output=True, text=True, timeout=90)
    kb = [int(x.split()[0]) for x in r.stdout.splitlines() if x.split()]
    if len(kb) != len(pastas):
        raise SemLeitura("não deu para medir a pasta de renders")
    guardar("falador_renders_gb", agora, round(sum(kb) / 2**20, 4))


# ---------------------------------------------------------------- Investigador
def coletar_card_investigador(agora: float, jira=None) -> None:
    from . import sdlc_agente
    man = db.one("SELECT manifest FROM apps WHERE name='investigador'")
    epico = (json.loads(man["manifest"]) if man else {}).get("jira_epic")
    if not epico:
        raise SemLeitura("o Investigador não tem épico no manifesto")
    cards = (jira or sdlc_agente._jira()).buscar(
        f'project = KAN AND parent = {epico} AND statusCategory = "To Do" ORDER BY created ASC')
    velho = cards[0] if cards else None
    criado = 0.0
    if velho:
        criado = datetime.strptime(velho["fields"]["created"], "%Y-%m-%dT%H:%M:%S.%f%z").timestamp()
    guardar("investigador_card_desde", agora, criado, {"card": velho["key"] if velho else None})


# ---------------------------------------------------------------- Obsidian
_CODIGO = re.compile(r"```.*?```|~~~.*?~~~|`[^`\n]*`", re.S)
_LINK = re.compile(r"\[\[([^\]\[|#\n'\",]+)(?:[|#][^\]\n]*)?\]\]")      # [['a', 'b']] é matriz de código, não link
_FONTE = re.compile(r"^\W*(?:fonte|source|origem|url|referência|referencia)s?\W*:\s*\S|https?://", re.I | re.M)


def _nome(alvo: str) -> str:
    return unicodedata.normalize("NFC", alvo.strip().split("/")[-1].removesuffix(".md")).lower()


def analisar_vault(notas: list[dict[str, Any]]) -> dict[str, Any]:
    """`notas`: [{nome, texto, nasceu, mudou}]. Link quebrado existe pelo menos desde a última edição da nota.

    O vault do Obsidian Graph é uma cópia achatada: a pasta vira prefixo do arquivo (`chats_code_CLAUDE.md` é `CLAUDE`).
    """
    nomes = [_nome(n["nome"]) for n in notas]
    saem: list[set[int]] = []
    quebrados, entram = [], set()
    for i, n in enumerate(notas):
        meus: set[int] = set()
        for alvo in sorted({_nome(a) for a in _LINK.findall(_CODIGO.sub(" ", n["texto"]))} - {""}):
            acha = {k for k, nome in enumerate(nomes) if nome == alvo or nome.endswith("_" + alvo)}
            if not acha:
                quebrados.append({"nota": n["nome"], "link": alvo, "desde": n["mudou"]})
            meus |= acha - {i}
        saem.append(meus)
        entram |= meus
    orfas = [{"nota": n["nome"], "nasceu": n["nasceu"]} for i, n in enumerate(notas) if not saem[i] and i not in entram]
    com_fonte = sum(1 for n in notas if _FONTE.search(n["texto"]))
    return {"total": len(notas), "orfas": orfas, "quebrados": quebrados, "com_fonte": com_fonte,
            "nasceram": [n["nasceu"] for n in notas]}


def pares_parecidos(textos: dict[str, str], limiar: float = SIMILAR) -> list[tuple[str, str, float]]:
    """Notas com quase o mesmo texto: trechos de 3 palavras em comum ÷ todos os trechos das duas.

    Não usa os embeddings do banco: em 22/12/2026 eles davam 1,0 para notas sem nada em comum.
    """
    trechos = {}
    for nome, texto in textos.items():
        p = re.findall(r"\w+", texto.lower())
        if len(p) >= 20:                            # nota quase vazia não tem o que comparar
            trechos[nome] = {tuple(p[i:i + 3]) for i in range(len(p) - 2)}
    nomes, pares = sorted(trechos), []
    for i, a in enumerate(nomes):
        for b in nomes[i + 1:]:
            x, y = trechos[a], trechos[b]
            if min(len(x), len(y)) >= limiar * max(len(x), len(y)):
                comum = len(x & y)
                s = comum / (len(x) + len(y) - comum)
                if s >= limiar:
                    pares.append((a, b, round(s, 3)))
    return sorted(pares, key=lambda q: -q[2])


def coletar_vault(agora: float) -> None:
    if not VAULT.is_dir():
        raise SemLeitura(f"o vault {VAULT} não existe")

    def ler():
        saida = []
        for p in VAULT.rglob("*.md"):
            st = p.stat()
            saida.append({"nome": p.name, "texto": p.read_text(errors="ignore"), "mudou": st.st_mtime,
                          "nasceu": getattr(st, "st_birthtime", st.st_mtime)})
        return saida
    notas = com_prazo(ler)
    r = analisar_vault(notas)
    if not r["total"]:
        raise SemLeitura("o vault está vazio")
    guardar("obsidian_orfas", agora, len(r["orfas"]), {"orfas": r["orfas"], "nasceram": r["nasceram"]})
    guardar("obsidian_quebrados", agora, len(r["quebrados"]),
            {"mais_velho": min(r["quebrados"], key=lambda q: q["desde"]) if r["quebrados"] else None})
    guardar("obsidian_fonte_pct", agora, round(100 * r["com_fonte"] / r["total"], 1), {"com_fonte": r["com_fonte"], "total": r["total"]})
    pares = pares_parecidos({n["nome"]: n["texto"] for n in notas})
    guardar("obsidian_duplicatas", agora, len(pares), {"notas": len(notas), "pares": pares[:5]})


# ---------------------------------------------------------------- Mac
def causa_da_queda(texto: str) -> str:
    m = re.search(r'"panicString"\s*:\s*"((?:[^"\\]|\\.)*)', texto)
    if m:
        frase = m[1].split("\\n")[0]
        return re.sub(r"^panic\([^)]*\):\s*", "", frase)[:140]
    m = re.search(r'"termination"\s*:\s*\{[^}]*"indicator"\s*:\s*"([^"]+)', texto) or \
        re.search(r'"exception"\s*:\s*\{[^}]*"type"\s*:\s*"([^"]+)', texto)
    return m[1][:140] if m else "causa não informada no relatório"


def datas_do_last(saida: str, agora: float) -> list[float]:
    """`last` não escreve o ano: data no futuro é do ano passado."""
    datas = []
    for m in re.finditer(r"^reboot time\s+\w{3} (\w{3} +\d+ \d+:\d+)", saida, re.M):
        ano = datetime.fromtimestamp(agora).year
        d = datetime.strptime(f"{ano} {m[1]}", "%Y %b %d %H:%M")
        datas.append((d if d.timestamp() <= agora + D else d.replace(year=ano - 1)).timestamp())
    return datas


def coletar_quedas(agora: float, pasta: Path | None = None) -> None:
    """Guarda cada relatório do macOS: ele some da pasta com o tempo, a contagem de 30 dias não pode sumir junto."""
    pasta = Path(pasta or quiron_memoria.RELATORIOS)
    if not pasta.is_dir():
        raise SemLeitura("a pasta de relatórios do macOS não existe")
    for padrao in quiron_memoria.PADROES:
        for p in pasta.glob(padrao):
            texto = p.read_text(errors="ignore")
            try:                                    # a 1ª linha diz a hora da queda; o arquivo pode ser gravado bem depois
                quando = datetime.strptime(json.loads(texto.split("\n", 1)[0])["timestamp"], "%Y-%m-%d %H:%M:%S.%f %z").timestamp()
            except (ValueError, KeyError):
                quando = p.stat().st_mtime
            guardar("mac_queda", quando, 1, {"arquivo": p.name, "causa": causa_da_queda(texto)})
    r = subprocess.run(["last", "reboot"], capture_output=True, text=True, timeout=20)
    guardar("mac_religou", agora, sum(ts > agora - 30 * D for ts in datas_do_last(r.stdout, agora)))


COLETORES: dict[str, tuple[float, Callable[[float], None]]] = {
    "tokens": (900, coletar_tokens),
    "fila_falador": (H, coletar_fila_falador),
    "renders": (H, coletar_renders),
    "card_investigador": (H, coletar_card_investigador),
    "vault": (H, coletar_vault),
    "quedas": (H, coletar_quedas),
}


def coletar(agora: float | None = None) -> dict[str, Any]:
    """Roda os coletores vencidos. Um que falha não derruba os outros e tenta de novo na próxima ronda."""
    agora = agora or time.time()
    estado = db.kv_get(KV) or {}
    for nome, (cada, fn) in COLETORES.items():
        antes = estado.get(nome) or {}
        if antes.get("ok") and agora - float(antes.get("em") or 0) < cada - 60:
            continue
        try:
            fn(agora)
            estado[nome] = {"em": agora, "ok": True, "erro": None}
        except Exception as e:  # noqa: BLE001
            log.warning("coleta de resultado %s falhou: %s", nome, e)
            estado[nome] = {"em": agora, "ok": False, "erro": str(e)[:200]}
        db.kv_set(KV, estado)
    db.execute("DELETE FROM resultado_coletas WHERE ts<?", (agora - GUARDA_DIAS * D,))
    return estado


def porque_falta(coletor: str) -> str:
    e = (db.kv_get(KV) or {}).get(coletor)
    if not e:
        return "a coleta ainda não rodou"
    return "a coleta acabou de começar" if e["ok"] else f"a coleta falhou: {e['erro']}"
