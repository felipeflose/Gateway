"""⛵ Caronte: o barqueiro. Todo erro atravessa com ele para o Tártaro e paga duas moedas.

Moeda 1 é quem pediu ou fez (o agente); moeda 2 é o que pediu ou fez (a ação). Com as duas ele escreve a explicação.
Sem moeda o erro não some: entra no Tártaro do mesmo jeito e fica "na margem" (explicação vazia) até alguém
descobrir. Parceiro N2: Érebo.

Ele só acrescenta `solicitante` e `explicacao`. Quem responde pelo erro (`agente`) e a identidade dele não mudam,
senão o histórico relido viraria erro novo.
"""
from __future__ import annotations

import json
import logging
import math
import re
import threading
import time

from . import atlas, db, panteao

log = logging.getLogger("gateway.caronte")
AGENTE = "caronte"
INTERVALO_PADRAO = 300
JANELA_S = 86400
# o agente de cada app; app fora desta lista paga com o próprio nome
AGENTE_DA_APP = {"falador": "orfeu", "investigador": "perseu", "pilulas": "pegaso", "obsidian-graph": "dedalo",
                 "mac-mini": "talos", "gateway": "gateway"}
# módulos que só transportam o pedido: o `agente` deles é o dono do assunto, não quem pediu
CANAIS = frozenset({"http", "catalog", "ai", "jira", "whatsapp"})
_DONO_CANAL = {"catalog": "mnemosine", "whatsapp": "hermes", "ai": "cerbero", "jira": "odisseu"}
APELIDOS = {"sdlc": "atlas", "prometeu_arena": "prometeu", "cura": "asclepio", "panteao": "olimpo"}
EXTRAS = ("olimpo", "zeus", "hercules", "iolau", "asclepio", "iris", "mentor", "gateway",
          "ariadne", "angelia", "jano", "limentino", "horai", "semideus")
_ROTA = re.compile(r"\b(?:GET|POST|PUT|PATCH|DELETE) /[\w/.#{}-]+")
# a Forja grava "NVIDIA <modelo> (<o quê>, <quem>): <erro>"
_NVIDIA = re.compile(r"NVIDIA \S+ \((\w+), ([\w-]+)[):]")
_worker: threading.Thread | None = None


def agente_valido(nome: str | None) -> str | None:
    """O nome, se é de alguém que pede ou faz (guardião, semideus, ajudante de app); canal e apelido vazio não são."""
    n = (nome or "").strip().lower()
    n = APELIDOS.get(n, n)
    if n.startswith("agente_") or n in panteao.PANTEAO or n in EXTRAS or n in AGENTE_DA_APP.values():
        return n
    return None


def _da_app(app: str | None) -> str | None:
    if not app or app == "admin":
        return None
    return AGENTE_DA_APP.get(app, app)


def _tarefa(task_id: str | None) -> dict:
    if not task_id:
        return {}
    r = db.one("SELECT t.app, t.category, t.kind, io.meta FROM ai_tasks t "
               "LEFT JOIN ai_task_io io ON io.task_id = t.task_id WHERE t.task_id=?", (task_id,))
    if not r:
        return {}
    try:
        meta = json.loads(r.get("meta") or "{}")
    except ValueError:
        meta = {}
    return {**r, "meta": meta}


def _delegacao(delegacao_id: str | None) -> dict:
    if not delegacao_id:
        return {}
    return db.one("SELECT origem, titulo FROM atlas_delegacoes WHERE delegacao_id=?", (delegacao_id,)) or {}


def quem_pediu(origem: str, agente: str | None, app: str | None, task_id: str | None = None,
               delegacao_id: str | None = None) -> str | None:
    t = _tarefa(task_id)
    if t:
        achado = agente_valido(t["meta"].get("caller")) or agente_valido(t.get("category")) or _da_app(t.get("app"))
        if achado:
            return achado
    if origem in CANAIS:
        if app or origem == "http":
            return _da_app(app)
        return agente_valido(agente) or _DONO_CANAL.get(origem)   # sem app não houve pedido: é o próprio serviço agindo (sessão caiu, faxina)
    return agente_valido(_delegacao(delegacao_id).get("origem")) or agente_valido(agente) or _da_app(app)


def o_que_pediu(acao: str | None, task_id: str | None = None, delegacao_id: str | None = None,
                texto: str | None = None) -> str | None:
    if (acao or "").strip():
        return acao.strip()[:120]
    t = _tarefa(task_id)
    if t.get("category"):
        return f"{t['category']}:{t.get('kind') or 'gerar'}"
    titulo = _delegacao(delegacao_id).get("titulo")
    if titulo:
        return titulo[:120]
    rota = _ROTA.search(texto or "")
    return rota.group(0)[:120] if rota else None


def cobrar(*, origem: str, agente: str | None, app: str | None, acao: str | None, task_id: str | None,
           delegacao_id: str | None, motivo: str, solicitante: str | None = None) -> tuple[str | None, str | None]:
    """(quem pediu, explicação). A explicação só existe com as duas moedas; falha aqui nunca perde o erro."""
    try:
        dito = _NVIDIA.search(motivo) if origem == "nvidia" else None
        if dito:   # quem pediu está escrito no erro; o `agente` (prometeu) é só quem cuida da Forja
            acao, solicitante = acao or f"nvidia:{dito[1]}", solicitante or dito[2]
        quem = agente_valido(solicitante) or quem_pediu(origem, agente, app, task_id, delegacao_id)
        oque = o_que_pediu(acao, task_id, delegacao_id, motivo)
        if not (quem and oque):
            return quem, None
        causa = motivo[len(oque) + 1:].strip() if motivo.startswith(oque + ":") else motivo
        return quem, f"{quem} pediu ou fez {oque} e deu errado: {causa}"[:600]
    except Exception as e:  # noqa: BLE001
        log.warning("Caronte não conseguiu cobrar as moedas: %s", e)
        return None, None


def atravessar_margem(limite: int = 500, desde: float | None = None) -> int:
    """Cobra de novo as moedas de quem está na margem (erro aberto sem explicação). Não mexe na data do erro.
    Com `desde`, cobra também os já fechados que mudaram de lá para cá (o histórico de antes dele)."""
    pagas = 0
    quais = "atualizado_em>?" if desde is not None else "status NOT IN ('resolvido','ignorado')"
    for r in db.query("SELECT erro_id, origem, agente, app, acao_origem, task_id, delegacao_id, motivo, erro_bruto "
                      f"FROM tartaro_erros WHERE {quais} AND explicacao IS NULL "
                      "ORDER BY CASE WHEN origem='http' AND app IS NULL THEN 1 ELSE 0 END, atualizado_em ASC LIMIT ?",
                      (*(() if desde is None else (desde,)), limite)):
        quem, explicacao = cobrar(origem=r["origem"], agente=r["agente"], app=r["app"], acao=r["acao_origem"],
                                  task_id=r["task_id"], delegacao_id=r["delegacao_id"],
                                  motivo=r["motivo"] or r["erro_bruto"] or "")
        if explicacao:
            db.execute("UPDATE tartaro_erros SET solicitante=?, explicacao=? WHERE erro_id=?",
                       (quem, explicacao, r["erro_id"]))
            pagas += 1
    return pagas


def _pct(parte: int, todo: int) -> float:
    return round(100.0 * parte / todo, 1) if todo else 100.0


def _ts_valido(valor) -> float | None:
    if isinstance(valor, bool) or valor is None:
        return None
    try:
        ts = float(valor)
    except (TypeError, ValueError):
        return None
    return ts if math.isfinite(ts) else None


def coletar_saude(agora: float | None = None) -> dict:
    agora = time.time() if agora is None else float(agora)
    linhas = db.query("SELECT origem, app, agente, categoria_erro, status, solicitante, explicacao, acao_origem, "
                      "atualizado_em FROM tartaro_erros WHERE status NOT IN ('resolvido','ignorado') "
                      "OR atualizado_em>?", (agora - 7 * JANELA_S,))
    abertos = [r for r in linhas if r["status"] not in ("resolvido", "ignorado")]
    margem = [r for r in abertos if not r["explicacao"]]
    devedores: dict[str, int] = {}
    for r in margem:
        devedores[r["origem"]] = devedores.get(r["origem"], 0) + 1

    def janela(segundos: int) -> dict:
        rs = [r for r in linhas
              if (ts := _ts_valido(r.get("atualizado_em"))) is not None and ts >= agora - segundos]
        return {"total": len(rs), "quem_pct": _pct(sum(bool(r["solicitante"]) for r in rs), len(rs)),
                "oque_pct": _pct(sum(bool(r["acao_origem"] or r["explicacao"]) for r in rs), len(rs)),
                "pagas_pct": _pct(sum(bool(r["explicacao"]) for r in rs), len(rs)),
                "causa_pct": _pct(sum(r["categoria_erro"] != "desconhecido" for r in rs), len(rs)),
                "por_origem": {o: _pct(sum(bool(r["explicacao"]) for r in rs if r["origem"] == o),
                                       sum(r["origem"] == o for r in rs)) for o in {r["origem"] for r in rs}},
                "por_app": {a: _pct(sum(bool(r["explicacao"]) for r in rs if r["app"] == a),
                                    sum(r["app"] == a for r in rs)) for a in {r["app"] for r in rs if r["app"]}}}

    datas_margem = [ts for r in margem if (ts := _ts_valido(r.get("atualizado_em"))) is not None]
    mais_antiga_s = max(0, round(agora - min(datas_margem, default=agora)))

    return {
        "abertos": len(abertos),
        "margem": len(margem),
        "margem_pct": _pct(len(margem), len(abertos)) if abertos else 0.0,
        "margem_mais_antiga_s": mais_antiga_s,
        "devedores": dict(sorted(devedores.items(), key=lambda x: -x[1])[:10]),
        "sem_responsavel": sum(not agente_valido(r["agente"]) and r["agente"] != "admin" for r in abertos),
        "dia": janela(JANELA_S),
        "semana": janela(7 * JANELA_S),
    }


def slos_agente(saude: dict | None = None) -> dict:
    s = saude or coletar_saude()
    return panteao.avaliar_slos([
        panteao.slo("ca_pagas", "Travessias com as duas moedas (24h)", s["dia"]["pagas_pct"], "%", ">= 95",
                    s["dia"]["pagas_pct"] >= 95, critica=True),
        panteao.slo("ca_quem", "Erros que dizem quem pediu (24h)", s["dia"]["quem_pct"], "%", ">= 95",
                    s["dia"]["quem_pct"] >= 95),
        panteao.slo("ca_margem", "Abertos parados na margem", s["margem_pct"], "%", "<= 10", s["margem_pct"] <= 10),
        panteao.slo("ca_velha", "Moeda devida há mais tempo", round(s["margem_mais_antiga_s"] / 3600, 1), "h",
                    "< 24", s["margem_mais_antiga_s"] < JANELA_S),
        panteao.slo("ca_responsavel", "Abertos sem agente responsável", s["sem_responsavel"], "", "<= 5",
                    s["sem_responsavel"] <= 5),
    ])


def rodar_ciclo() -> dict:
    """Ronda: cobra quem ficou na margem e confere as metas."""
    from . import tartaro   # tardio: o Tártaro chama o Caronte ao registrar
    tartaro.reclassificar_desconhecidos()
    pagas = atravessar_margem()
    # toda ronda: os fechados da última semana também ficam sem explicação se nunca foram cobrados (CA05, 7 dias)
    pagas += atravessar_margem(20000 if not db.kv_get("caronte_historico") else 2000, desde=time.time() - 7 * JANELA_S)
    db.kv_set("caronte_historico", time.time())
    s = coletar_saude()
    av = slos_agente(s)
    ruins = [x["nome"] for x in av["violados"]]
    panteao.marcar_passo(AGENTE, "vigiando", "margem", f"{pagas} moedas cobradas, {s['margem']} na margem. "
                         + ("Metas em dia" if not ruins else "Fora da meta: " + ", ".join(ruins)))
    return {"ok": True, "pagas": pagas, "margem": s["margem"], "nota_slos_pct": av["nota_slos_pct"],
            "violados": ruins}


def diagnosticar_com_ia(*, pedir=None) -> dict:
    s = coletar_saude()
    prompt = ("Você é Caronte, o barqueiro do Gateway: todo erro atravessa para o Tártaro dizendo quem pediu e o que "
              "pediu. Seu parceiro N2 é Érebo.\nDiga quais origens ainda não pagam as moedas e o que mudar nelas. "
              'Responda SOMENTE em JSON (pt-BR): {"diagnostico":"...", "acoes_imediatas":["..."]}\n\n'
              + json.dumps({k: s[k] for k in ("abertos", "margem", "devedores")}, ensure_ascii=False))
    resp = (pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t)))(prompt, "margem do Caronte")
    if not resp.get("ok"):
        return {"ok": False, "error": resp.get("error")}
    dados = atlas._extrair_json(resp.get("response", "")) or {}
    diag = {"quando": time.time(), "modelo": resp.get("model", ""), **dados}
    db.kv_set("caronte_diagnostico", diag)
    return {"ok": True, **diag}


def estado_completo() -> dict:
    s = coletar_saude()
    av = slos_agente(s)
    return panteao.estado_agente_generico(AGENTE, _worker, extra={"saude": s, "slos": av["slos"],
                                                                  "nota_slos_pct": av["nota_slos_pct"]})


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not panteao.ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(90)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo()
            except Exception as e:  # noqa: BLE001
                log.warning("Caronte erro na ronda: %s", e, exc_info=True)
            time.sleep(max(120, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="caronte-agente", daemon=True)
    _worker.start()
    return _worker
