"""Sala de controle: GET /controle mostra o que acontece agora e 400 métricas, todas calculadas do banco.

Cada grupo é uma consulta agrupada; o que não tem dado sai como `None` ("sem dado" na tela), nunca inventado.
"""
from __future__ import annotations

import fcntl
import json
import re
import subprocess
import threading
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse

from . import ariadne, auth, config, db, janela, jano, limentino, viagem

router = APIRouter()
PAGINA = Path(__file__).with_name("controle.html")
JANELAS = {"1h": 3600, "24h": 86400, "7d": 7 * 86400}
AGENTES = ("governanca_openmetadata", "general", "chat", "socrates", "investigador", "sdlc", "videos", "odisseu",
           "hercules", "ficha_tecnica", "prometeu_arena", "copa_redatores", "atlas", "prova_codigo", "prometeu")
MODULOS = ("socrates", "prometeu", "cerbero", "ai", "olimpo", "http", "core", "sdlc", "hermes", "odisseu")
SEVERIDADES = ("todas", "baixa", "media", "alta", "critica")
ERRO = "('error','erro','failed')"
VALIDADE_S = 30
_cache: dict = {"em": 0.0, "dados": None}


def _m(chave, grupo, nome, janela, valor, unidade=""):
    if isinstance(valor, float):
        valor = round(valor, 2)
    return {"id": chave, "grupo": grupo, "nome": nome, "janela": janela, "valor": valor, "unidade": unidade}


def _por(sql: str, params: tuple) -> dict:
    return {r["chave"]: dict(r) for r in db.query(sql, params)}


def _fila(agora):
    """135: 15 agentes × 3 janelas × (tarefas, falhas, duração média)."""
    out = []
    for j, seg in JANELAS.items():
        linhas = _por("SELECT category AS chave, COUNT(*) AS n, SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS f, "
                      "AVG(duration_s) AS d FROM ai_tasks WHERE created_at>=? GROUP BY category", (agora - seg,))
        for a in AGENTES:
            r = linhas.get(a, {})
            out += [_m(f"fila.{a}.tarefas.{j}", "Fila de IA", f"{a}: tarefas", j, int(r.get("n") or 0)),
                    _m(f"fila.{a}.falhas.{j}", "Fila de IA", f"{a}: falhas", j, int(r.get("f") or 0)),
                    _m(f"fila.{a}.duracao.{j}", "Fila de IA", f"{a}: duração média", j, r.get("d"), "s")]
    return out


def _auditoria(agora):
    """150: 10 módulos × 3 janelas × (eventos, erros, % de erro, latência média, ações distintas)."""
    out = []
    for j, seg in JANELAS.items():
        linhas = _por(f"SELECT module AS chave, COUNT(*) AS n, SUM(CASE WHEN status IN {ERRO} THEN 1 ELSE 0 END) AS e, "
                      "AVG(latency_ms) AS lat, COUNT(DISTINCT action) AS acoes FROM audit_events WHERE ts>=? "
                      "GROUP BY module", (agora - seg,))
        for mod in MODULOS:
            r = linhas.get(mod, {})
            n, e = int(r.get("n") or 0), int(r.get("e") or 0)
            lat = r.get("lat")
            for chave, nome, valor, un in (("eventos", "eventos", n, ""), ("erros", "erros", e, ""),
                                           ("pct", "% de erro", 100.0 * e / n if n else None, "%"),
                                           ("latencia", "latência média", None if lat is None else float(lat), "ms"),
                                           ("acoes", "ações distintas", int(r.get("acoes") or 0), "")):
                out.append(_m(f"audit.{mod}.{chave}.{j}", "Auditoria", f"{mod}: {nome}", j, valor, un))
    return out


def _tartaro(agora):
    """45: 5 severidades × 3 janelas × (erros novos, resolvidos, ocorrências)."""
    out = []
    for j, seg in JANELAS.items():
        desde = agora - seg
        linhas = _por("SELECT severidade AS chave, SUM(CASE WHEN criado_em>=? THEN 1 ELSE 0 END) AS novos, "
                      "SUM(CASE WHEN resolvido_em>=? THEN 1 ELSE 0 END) AS resolvidos, "
                      "SUM(CASE WHEN atualizado_em>=? THEN ocorrencias ELSE 0 END) AS oc FROM tartaro_erros "
                      "GROUP BY severidade", (desde, desde, desde))
        for s in SEVERIDADES:
            rs = linhas.values() if s == "todas" else [linhas.get(s, {})]
            for chave, nome, col in (("novos", "erros novos", "novos"), ("resolvidos", "resolvidos", "resolvidos"),
                                     ("ocorrencias", "ocorrências", "oc")):
                out.append(_m(f"tartaro.{s}.{chave}.{j}", "Erros (Tártaro)", f"severidade {s}: {nome}", j,
                              int(sum(r.get(col) or 0 for r in rs))))
    return out


def _jano_historico() -> list[dict]:
    arq = config.DATA_DIR / "jano" / "historico.jsonl"
    if not arq.is_file():
        return []
    out = []
    for linha in arq.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(linha))
        except ValueError:
            pass
    return out


def _entregas(agora):
    """45: 3 janelas × 15 medidas de esteira, Jano, Hércules e totais da fila."""
    deploys, jano = db.kv_get("sdlc_deploys") or [], _jano_historico()
    out = []
    for j, seg in JANELAS.items():
        desde = agora - seg
        dp = [d for d in deploys if d.get("quando", 0) >= desde]
        ja = [d.get("status") for d in jano if d.get("quando", 0) >= desde]
        leads = [d["lead_time_s"] for d in dp if d.get("status") == "aplicado" and d.get("lead_time_s") is not None]
        try:
            h = _por("SELECT status AS chave, COUNT(*) AS n FROM hercules_trabalhos WHERE criado_em>=? GROUP BY status",
                     (desde,))
        except Exception:  # noqa: BLE001  (a tabela só existe depois da primeira rodada do Hércules)
            h = {}
        f = db.query("SELECT COUNT(*) AS n, SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS falhas, "
                     "SUM(CASE WHEN status='cancelled' THEN 1 ELSE 0 END) AS canc, SUM(eval_count) AS tokens, "
                     "AVG(started_at-created_at) AS espera FROM ai_tasks WHERE created_at>=?", (desde,))[0]
        medidas = [
            ("esteira.aplicados", "Esteira: cards aplicados", sum(d.get("status") == "aplicado" for d in dp), ""),
            ("esteira.falhas", "Esteira: falhas", sum(d.get("status") == "falhou" for d in dp), ""),
            ("esteira.revertidos", "Esteira: revertidos", sum(d.get("status") == "revertido" for d in dp), ""),
            ("esteira.lead", "Esteira: tempo médio até entregar", sum(leads) / len(leads) if leads else None, "s"),
            ("jano.promovidos", "Jano: promovidos para a prod", ja.count("promovido"), ""),
            ("jano.reprovados", "Jano: reprovados no QA", ja.count("reprovado_qa"), ""),
            ("jano.revertidos", "Jano: desfeitos na prod", ja.count("revertido"), ""),
            ("hercules.aplicados", "Hércules: consertos aplicados", int(h.get("aplicado", {}).get("n") or 0), ""),
            ("hercules.erros", "Hércules: rodadas com erro", int(h.get("erro", {}).get("n") or 0), ""),
            ("hercules.revertidos", "Hércules: consertos desfeitos", int(h.get("revertido", {}).get("n") or 0), ""),
            ("fila.total", "Fila: tarefas no total", int(f["n"] or 0), ""),
            ("fila.falhas", "Fila: falhas no total", int(f["falhas"] or 0), ""),
            ("fila.canceladas", "Fila: canceladas", int(f["canc"] or 0), ""),
            ("fila.tokens", "Fila: tokens gerados", int(f["tokens"] or 0), ""),
            ("fila.espera", "Fila: espera média", None if f["espera"] is None else float(f["espera"]), "s"),
        ]
        out += [_m(f"{c}.{j}", "Entregas e agentes", n, j, v, u) for c, n, v, u in medidas]
    return out


def _maquina(agora):
    """25: (memória livre, swap, wired, disco, pressão) × (atual, mínimo, máximo, média 24 h, média 7 dias)."""
    linhas = [dict(r) for r in db.query("SELECT ts, livre_gb, swap_gb, wired_gb, disco_gb, nivel FROM memoria_leituras "
                                        "WHERE ts>=? ORDER BY ts", (agora - JANELAS["7d"],))]
    out = []
    for col, nome, un in (("livre_gb", "Memória livre", "GB"), ("swap_gb", "Swap", "GB"), ("wired_gb", "Wired", "GB"),
                          ("disco_gb", "Disco", "GB"), ("nivel", "Nível de pressão", "")):
        semana = [float(r[col]) for r in linhas if r[col] is not None]
        dia = [float(r[col]) for r in linhas if r[col] is not None and r["ts"] >= agora - 86400]
        for chave, rotulo, janela, valor in (
                ("atual", "última leitura", "7d", semana[-1] if semana else None),
                ("min", "mínimo", "7d", min(semana) if semana else None),
                ("max", "máximo", "7d", max(semana) if semana else None),
                ("media24h", "média", "24h", sum(dia) / len(dia) if dia else None),
                ("media7d", "média", "7d", sum(semana) / len(semana) if semana else None)):
            out.append(_m(f"maquina.{col}.{chave}", "Máquina", f"{nome}: {rotulo}", janela, valor, un))
    return out


def metricas(agora: float | None = None) -> list[dict]:
    agora = agora or time.time()
    return _fila(agora) + _auditoria(agora) + _tartaro(agora) + _entregas(agora) + _maquina(agora)


def quadro_do_jano() -> dict:
    """🚪 Jano agora: ligado?, o que está na prod e no QA, a fila e as últimas entregas com o motivo."""
    fila = []
    for arq in sorted((config.DATA_DIR / "jano" / "fila").glob("*.json")):
        try:
            fila.append(json.loads(arq.read_text(encoding="utf-8")))
        except (OSError, ValueError):      # o Jano pode tirar o pedido enquanto a tela lê
            pass

    def commit(pasta):
        if not pasta.is_dir():
            return ""
        return jano._git(pasta, "log", "-1", "--format=%h %s").stdout.strip()

    return {"ligado": jano.ativo(), "prod": commit(jano.PROD), "qa": commit(jano.QA), "fila": fila,
            "entregas": _jano_historico()[-10:][::-1]}


def acontecendo() -> dict:
    """O que está acontecendo neste momento: tarefa rodando, fila e os últimos eventos."""
    tarefas = [dict(r) for r in db.query(
        "SELECT app, category, title, model, status, created_at FROM ai_tasks WHERE status IN ('running','queued') "
        "ORDER BY CASE WHEN status='running' THEN 0 ELSE 1 END, created_at LIMIT 30")]
    eventos = [dict(r) for r in db.query(
        "SELECT ts, module, action, app, target, status, error FROM audit_events WHERE module<>'http' "
        "ORDER BY ts DESC LIMIT 40")]
    return {"tarefas": tarefas, "eventos": eventos}


@router.post("/v1/admin/jano/ambiente/{amb}/{acao}")
def ambiente_do_jano(amb: str, acao: str, _: str = Depends(auth.require_admin)):
    """O botão da aba do Jano: pede ao Limentino. Ligar o QA copia os dados, por isso roda em segundo plano."""
    if amb not in limentino.AMBS or acao not in ("ligar", "desligar"):
        raise HTTPException(400, "ambiente ou ação inválidos")
    f = limentino.ligar if acao == "ligar" else limentino.desligar
    threading.Thread(target=f, args=(amb, "painel"), daemon=True).start()
    return {"ok": True}


_rio: dict = {"em": 0.0, "dados": None}


@router.get("/v1/admin/jano/rio")
def rio_do_jano(_: str = Depends(auth.require_admin)):
    """Números do gráfico fluvial do Jano. São milhares de cards no Jira, por isso vale 10 min."""
    if not _rio["dados"] or time.time() - _rio["em"] > 600:
        from . import jano_guardiao, rio, sdlc_agente
        issues = sdlc_agente._jira().buscar_todos("project = KAN", max_total=10000)
        refinados = db.one("SELECT COUNT(*) AS n FROM odisseu_cards")["n"]
        _rio.update(em=time.time(), dados=rio.contar(issues, jano_guardiao.historico(), refinados,
                                                     db.kv_get("sdlc_execucoes") or []))
    m = viagem.metricas()
    circe = next(x["agora"] for x in m["ilhas"] if x["ilha"] == "circe")
    return {**_rio["dados"], "com_erro": circe, "ambientes": limentino.status(), "metricas": m}      # os portões são ao vivo


@router.get("/v1/admin/jano/eventos")
def eventos_do_jano(_: str = Depends(auth.require_admin)):
    """O que o barco encena: barato (só banco e histórico), o painel pergunta a cada 10 s."""
    return viagem.eventos()


@router.get("/v1/admin/ariadne")
def quadro_da_ariadne(_: str = Depends(auth.require_admin)):
    return ariadne.quadro()


_MERGE_QA = re.compile(r"^Merge branch '([^']+)' into qa\b")


def _trava_jano_ocupada(arq: Path) -> bool:
    if not arq.exists():
        return False
    try:
        with open(arq, "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(f, fcntl.LOCK_UN)
            return False
    except BlockingIOError:
        return True
    except OSError:
        return False


def _processo_jano() -> dict | None:
    try:
        out = subprocess.run(["ps", "-eo", "pid=,ppid=,etime=,command="], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    procs = []
    for ln in out.splitlines():
        p = ln.strip().split(None, 3)
        if len(p) == 4 and p[0].isdigit() and p[1].isdigit():
            procs.append((int(p[0]), int(p[1]), p[2], p[3]))
    raiz = next((x for x in procs if "gateway.jano" in x[3] and "jano_ramo" not in x[3]), None)
    if not raiz:
        return None
    arvore = {raiz[0]}
    mudou = True
    while mudou:
        mudou = False
        for pid, ppid, _, _ in procs:
            if ppid in arvore and pid not in arvore:
                arvore.add(pid)
                mudou = True
    filhos = [cmd for pid, _, _, cmd in procs if pid in arvore and pid != raiz[0]]
    return {"pid": raiz[0], "tempo": raiz[2], "filhos": filhos}


def _ramo_no_qa(qa: Path, prod: Path, prefixo: str = "") -> str:
    if not qa.is_dir() or not prod.is_dir():
        return ""
    h_qa, h_prod = jano._head(qa), jano._head(prod)
    if not h_qa or h_qa == h_prod:
        return ""
    msg = jano._git(qa, "log", "-1", "--format=%s").stdout.strip()
    m = _MERGE_QA.match(msg)
    return f"{prefixo}{m.group(1)}" if m else ""


def _ultimas_linhas_jano_log(n: int = 12) -> list[str]:
    arq = jano.PROD / "logs" / "jano.log"
    try:
        linhas = [ln for ln in arq.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
        return linhas[-n:]
    except OSError:
        return []


def jano_agora(*, proc_fn=None, trava_fn=None, ramo_qa_fn=None) -> dict:
    """Estado ao vivo da subida do Jano: etapa atual, ramo em andamento, fila na ordem de execução e log recente."""
    pasta = config.DATA_DIR / "jano"
    fila = []
    fila_dir = pasta / "fila"
    if fila_dir.is_dir():
        for arq in sorted(fila_dir.glob("*.json"), key=lambda p: p.stat().st_mtime):
            try:
                fila.append(json.loads(arq.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass
    trava = trava_fn() if trava_fn is not None else _trava_jano_ocupada(pasta / "trava")
    proc = proc_fn() if proc_fn is not None else _processo_jano()
    trabalhando = bool(trava or proc)
    if ramo_qa_fn is not None:
        ramo_qa = ramo_qa_fn() or ""
    else:
        ramo_qa = _ramo_no_qa(jano.QA, jano.PROD) or _ramo_no_qa(jano.sdlc_qa(), jano.sdlc_prod(), "sdlc:")
    ramo_atual = ramo_qa or (fila[0].get("ramo", "") if trabalhando and fila else "")
    filhos_txt = " ".join((proc or {}).get("filhos") or [])
    if not trabalhando:
        etapa, etapa_label, etapa_idx = "ocioso", "Aguardando próxima janela ou pedido", -1
    elif "reiniciar_ocioso" in filhos_txt or "launchctl" in filhos_txt:
        etapa, etapa_label, etapa_idx = "promovendo", "Promovendo para prod e reiniciando ocioso", 4
    elif any(k in filhos_txt for k in ("pg_dump", "pg_restore", "Gateway-qa")):
        etapa, etapa_label, etapa_idx = "fumaca_qa", "Copiando dados e fumaça no QA (:3060)", 3
    elif "pytest" in filhos_txt:
        if ramo_qa:
            etapa, etapa_label, etapa_idx = "testes_qa", "Rodando suíte pytest no QA com a mudança", 2
        else:
            etapa, etapa_label, etapa_idx = "baseline", "Rodando suíte pytest baseline no QA", 1
    else:
        etapa, etapa_label, etapa_idx = "preparando", "Preparando ramo no QA", 1
    return {
        "ligado": jano.ativo(),
        "trabalhando": trabalhando,
        "ramo_atual": ramo_atual,
        "etapa": etapa,
        "etapa_label": etapa_label,
        "etapa_idx": etapa_idx,
        "tempo": (proc or {}).get("tempo", ""),
        "pid": (proc or {}).get("pid"),
        "janela": janela.agenda(quantas=2),
        "fila": fila,
        "entregas_recentes": _jano_historico()[-8:][::-1],
        "log": _ultimas_linhas_jano_log(12),
    }


@router.get("/v1/admin/jano/agora")
def jano_ao_vivo(_: str = Depends(auth.require_admin)):
    return jano_agora()


@router.get("/v1/admin/jano/ambientes")
def ambientes_do_jano(_: str = Depends(auth.require_admin)):
    return {**limentino.status(), "itaca": viagem.itaca(), "ariadne": ariadne.resumo()}


@router.get("/controle", response_class=HTMLResponse)
def pagina():
    return HTMLResponse(PAGINA.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"})


@router.get("/v1/admin/controle")
def dados(_: str = Depends(auth.require_admin)):
    if not _cache["dados"] or time.time() - _cache["em"] > VALIDADE_S:
        _cache.update(em=time.time(), dados=metricas())
    return {"calculado_em": _cache["em"], "metricas": _cache["dados"], "agora": acontecendo(),
            "jano": quadro_do_jano()}
