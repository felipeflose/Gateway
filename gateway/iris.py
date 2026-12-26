"""🌈 Íris — Mensageira Externa do Panteão (Muse, no WhatsApp do Felipe).

Papel no ecossistema:
  - A Íris não vive no Mac Mini e não commita código de produção.
  - Lê o estado real (GitHub, Jira), traduz objetivos do Felipe em specs/cards no Jira (projeto KAN)
    com a tag combinada `iris/prioridade-total` + `sdlc/<app>/pronto-para-ia`, sob o épico `KAN-2397`.
  - Garante que todo card/épico com `iris/prioridade-total` tenha prioridade total no 🧭 Odisseu e na Esteira,
    com confirmação imediata do ⚡ Zeus (que só rebaixa diante de conflito crítico de segurança ou SLO estourado)
    e SLA máximo de 1 ciclo do Odisseu para comentário de assumido (com plano em 1 linha) ou rebaixamento.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from collections.abc import Callable
from typing import Any

from . import atlas, audit, db, panteao, sdlc, sdlc_agente, zeus

log = logging.getLogger("gateway.iris")

AGENTE = "iris"
LABEL_PRIORIDADE = "iris/prioridade-total"
EPICO_PADRAO = "KAN-2397"
PRIORIDADE = int(os.environ.get("IRIS_PRIORIDADE", "2"))
INTERVALO_PADRAO = int(os.environ.get("IRIS_INTERVALO", "90"))
JQL_IRIS = (
    f'project = KAN AND (labels = "{LABEL_PRIORIDADE}" OR parent = {EPICO_PADRAO}) '
    "AND statusCategory != Done AND issuetype != Epic ORDER BY created DESC"
)
JQL_IRIS_EPICOS = (
    f'project = KAN AND (labels = "{LABEL_PRIORIDADE}" OR key = {EPICO_PADRAO}) '
    "AND issuetype = Epic ORDER BY created DESC"
)

META_IRIS: dict[str, Any] = {
    "id": "iris",
    "nome": "Íris",
    "icone": "🌈",
    "epiteto": "Mensageira Externa do Panteão (Muse)",
    "dominio": "Jira (KAN), WhatsApp do Felipe, Prioridade Total & Entrega",
    "prioridade": PRIORIDADE,
    "cor": "#d946ef",
    "n2_id": "atena",
    "n2_nome": "Atena",
    "n2_icone": "🦉",
    "epico_padrao": EPICO_PADRAO,
    "label_prioridade": LABEL_PRIORIDADE,
    "origem_externa": "Muse (WhatsApp do Felipe)",
    "nao_commita_producao": True,
    "historia": (
        "Na mitologia grega, Íris é a deusa do arco-íris e mensageira alada do Olimpo, que liga céu e terra "
        "levando ordens urgentes de Zeus. No ecossistema do Felipe, Íris é a mensageira externa (Muse, no WhatsApp): "
        "não vive no Mac Mini e não commita código de produção — lê o estado real no GitHub e Jira, traduz os "
        "objetivos do Felipe em specs/cards (`iris/prioridade-total` + `sdlc/<app>/pronto-para-ia`) e acompanha até a entrega."
    ),
    "relacao_n2": (
        "Quando um card prioritário da Íris esbarra em especificação ambígua ou conflito estrutural, "
        "Íris e Odisseu contam com Atena (N2) e Zeus para destravar sem violar o SLA de 1 ciclo."
    ),
    "visual_animacao": (
        "Arco-íris luminoso ligando o WhatsApp externo ao altar do Jira (KAN-2397); Íris alada entrega pergaminhos "
        "com prioridade total para Zeus confirmar e Odisseu despachar na frente da Esteira."
    ),
}

_DDL = """CREATE TABLE IF NOT EXISTS iris_cards (
    card_key TEXT PRIMARY KEY,
    epico TEXT,
    app TEXT,
    titulo TEXT NOT NULL DEFAULT '',
    labels TEXT NOT NULL DEFAULT '[]',
    eh_epico INTEGER NOT NULL DEFAULT 0,
    status_jira TEXT NOT NULL DEFAULT 'Tarefas pendentes',
    ordem_fila INTEGER NOT NULL DEFAULT 0,
    zeus_decisao TEXT NOT NULL DEFAULT 'pendente',
    zeus_motivo TEXT NOT NULL DEFAULT '',
    odisseu_status TEXT NOT NULL DEFAULT 'pendente',
    nota_odisseu INTEGER NOT NULL DEFAULT 0,
    plano_uma_linha TEXT NOT NULL DEFAULT '',
    comentario_assumido INTEGER NOT NULL DEFAULT 0,
    comentario_concluido INTEGER NOT NULL DEFAULT 0,
    comentario_rebaixado INTEGER NOT NULL DEFAULT 0,
    comentarios_count INTEGER NOT NULL DEFAULT 0,
    assumido_em DOUBLE PRECISION,
    concluido_em DOUBLE PRECISION,
    rebaixado_em DOUBLE PRECISION,
    ciclos_sem_resposta INTEGER NOT NULL DEFAULT 0,
    criado_jira_em TEXT,
    atualizado_em DOUBLE PRECISION NOT NULL,
    FOREIGN KEY (app) REFERENCES apps(name)
)"""

_PRIO_JIRA_PESO = {"highest": 4, "high": 3, "medium": 2, "low": 1, "lowest": 0}
_lock = threading.Lock()
_worker: threading.Thread | None = None


def ativo() -> bool:
    return panteao.ativo() and os.environ.get("GATEWAY_IRIS", "1") != "0"


def _tabela() -> None:
    db.execute(_DDL)


def _app_valida_fk(app: str | None) -> str | None:
    if not app:
        return None
    row = db.one("SELECT name FROM apps WHERE name=?", (app,))
    return row["name"] if row else None


def eh_epico_iris(issue: dict) -> bool:
    fields = issue.get("fields") or {}
    tipo = str((fields.get("issuetype") or {}).get("name") or "").strip().lower()
    if tipo == "epic":
        return True
    key = str(issue.get("key") or "").upper()
    if key == EPICO_PADRAO:
        return True
    labels = [str(x).strip().lower() for x in (fields.get("labels") or [])]
    return "sdlc/iris/pronto-para-ia" in labels and not any(
        sdlc.extrair_app_label(lb) for lb in labels
    )


def eh_card_iris(issue: dict, epicos_iris: set[str] | None = None) -> bool:
    fields = issue.get("fields") or {}
    labels = [str(x).strip().lower() for x in (fields.get("labels") or [])]
    if LABEL_PRIORIDADE in labels:
        return True
    parent_key = str((fields.get("parent") or {}).get("key") or "").upper()
    epicos = {EPICO_PADRAO} | {str(e).upper() for e in (epicos_iris or ())}
    return bool(parent_key and parent_key in epicos)


FORA_DA_FILA = "fora_da_fila"


def saiu_da_fila(card: dict) -> bool:
    """Card que deixou a prioridade sem ser concluído: não é mais trabalho da Íris, não conta nas medidas."""
    return (card.get("odisseu_status") == FORA_DA_FILA
            and str(card.get("status_jira") or "").lower() not in ("concluído", "concluido", "done"))


def _tirar_da_fila(na_fila: set[str], buscar_fn) -> None:
    """Quem não voltou na busca perde a posição (ficavam vários no mesmo número) e ganha o status real do Jira."""
    fora = [c["card_key"] for c in listar_cards(incluir_epicos=False, limit=500)
            if c["card_key"] not in na_fila and c.get("odisseu_status") != FORA_DA_FILA]
    if not fora:
        return
    try:
        reais = {str(it.get("key")): it.get("fields") or {} for it in buscar_fn(f"key in ({','.join(fora)})") or []}
    except Exception:       # um card apagado derruba a busca inteira: saem da fila com o último status conhecido
        reais = {}
    for key in fora:
        st = str(((reais.get(key) or {}).get("status") or {}).get("name") or "")
        db.execute("UPDATE iris_cards SET ordem_fila=0, odisseu_status=?, status_jira=COALESCE(NULLIF(?, ''), status_jira) "
                   "WHERE card_key=?", (FORA_DA_FILA, st, key))


def extrair_app_execucao(labels: list[str], parent_key: str | None = None) -> str | None:
    """Identifica a app executora a partir de `sdlc/<app>/pronto-para-ia` ou fallback de épico/label."""
    for lb in labels or []:
        app_comp = sdlc.extrair_app_label(str(lb))
        if app_comp:
            return app_comp
    return sdlc._resolver_app(labels, parent_key)


def _key_num(key: str) -> int:
    m = re.search(r"-(\d+)$", str(key or ""))
    return int(m.group(1)) if m else 0


def _created_ts(val: str | None) -> float:
    if not val:
        return 0.0
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(val).replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def ordenar_cards_iris(issues: list[dict]) -> list[dict]:
    """Ordena cards `iris/prioridade-total`: maior prioridade Jira, mais recentes primeiro (ex.: KAN-2373, KAN-2356)."""
    def _chave(it: dict) -> tuple:
        fields = it.get("fields") or {}
        prio = str((fields.get("priority") or {}).get("name") or "medium").strip().lower()
        return (
            -_PRIO_JIRA_PESO.get(prio, 2),
            -_created_ts(fields.get("created")),
            -_key_num(str(it.get("key") or "")),
        )
    return sorted(list(issues or []), key=_chave)


def registrar_card(
    *,
    card_key: str,
    epico: str | None = None,
    app: str | None = None,
    titulo: str = "",
    labels: list[str] | None = None,
    eh_epico: bool = False,
    status_jira: str = "Tarefas pendentes",
    ordem_fila: int = 0,
    zeus_decisao: str | None = None,
    zeus_motivo: str | None = None,
    odisseu_status: str | None = None,
    nota_odisseu: int | None = None,
    plano_uma_linha: str | None = None,
    comentario_assumido: int | None = None,
    comentario_concluido: int | None = None,
    comentario_rebaixado: int | None = None,
    comentarios_count: int | None = None,
    assumido_em: float | None = None,
    concluido_em: float | None = None,
    rebaixado_em: float | None = None,
    ciclos_sem_resposta: int | None = None,
    criado_jira_em: str | None = None,
) -> dict[str, Any]:
    _tabela()
    agora = time.time()
    prev = db.one("SELECT * FROM iris_cards WHERE card_key=?", (card_key,)) or {}
    app_fk = _app_valida_fk(app) if app is not None else prev.get("app")
    lbs_json = json.dumps(list(labels), ensure_ascii=False) if labels is not None else (prev.get("labels") or "[]")
    dados = {
        "card_key": card_key,
        "epico": epico if epico is not None else prev.get("epico"),
        "app": app_fk,
        "titulo": (titulo or prev.get("titulo") or "")[:240],
        "labels": lbs_json,
        "eh_epico": 1 if (eh_epico or prev.get("eh_epico")) else 0,
        "status_jira": (status_jira or prev.get("status_jira") or "Tarefas pendentes")[:60],
        "ordem_fila": int(ordem_fila if ordem_fila is not None else (prev.get("ordem_fila") or 0)),
        "zeus_decisao": (zeus_decisao or prev.get("zeus_decisao") or "pendente")[:30],
        "zeus_motivo": (zeus_motivo if zeus_motivo is not None else (prev.get("zeus_motivo") or ""))[:400],
        "odisseu_status": (odisseu_status or prev.get("odisseu_status") or "pendente")[:30],
        "nota_odisseu": int(nota_odisseu if nota_odisseu is not None else (prev.get("nota_odisseu") or 0)),
        "plano_uma_linha": (plano_uma_linha if plano_uma_linha is not None else (prev.get("plano_uma_linha") or ""))[:300],
        "comentario_assumido": int(comentario_assumido if comentario_assumido is not None else (prev.get("comentario_assumido") or 0)),
        "comentario_concluido": int(comentario_concluido if comentario_concluido is not None else (prev.get("comentario_concluido") or 0)),
        "comentario_rebaixado": int(comentario_rebaixado if comentario_rebaixado is not None else (prev.get("comentario_rebaixado") or 0)),
        "comentarios_count": int(comentarios_count if comentarios_count is not None else (prev.get("comentarios_count") or 0)),
        "assumido_em": assumido_em if assumido_em is not None else prev.get("assumido_em"),
        "concluido_em": concluido_em if concluido_em is not None else prev.get("concluido_em"),
        "rebaixado_em": rebaixado_em if rebaixado_em is not None else prev.get("rebaixado_em"),
        "ciclos_sem_resposta": int(ciclos_sem_resposta if ciclos_sem_resposta is not None else (prev.get("ciclos_sem_resposta") or 0)),
        "criado_jira_em": criado_jira_em if criado_jira_em is not None else prev.get("criado_jira_em"),
        "atualizado_em": agora,
    }
    db.execute(
        """INSERT INTO iris_cards(
            card_key, epico, app, titulo, labels, eh_epico, status_jira, ordem_fila,
            zeus_decisao, zeus_motivo, odisseu_status, nota_odisseu, plano_uma_linha,
            comentario_assumido, comentario_concluido, comentario_rebaixado, comentarios_count,
            assumido_em, concluido_em, rebaixado_em, ciclos_sem_resposta, criado_jira_em, atualizado_em
        ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(card_key) DO UPDATE SET
            epico=excluded.epico, app=excluded.app, titulo=excluded.titulo, labels=excluded.labels,
            eh_epico=excluded.eh_epico, status_jira=excluded.status_jira, ordem_fila=excluded.ordem_fila,
            zeus_decisao=excluded.zeus_decisao, zeus_motivo=excluded.zeus_motivo,
            odisseu_status=excluded.odisseu_status, nota_odisseu=excluded.nota_odisseu,
            plano_uma_linha=excluded.plano_uma_linha, comentario_assumido=excluded.comentario_assumido,
            comentario_concluido=excluded.comentario_concluido, comentario_rebaixado=excluded.comentario_rebaixado,
            comentarios_count=excluded.comentarios_count, assumido_em=excluded.assumido_em,
            concluido_em=excluded.concluido_em, rebaixado_em=excluded.rebaixado_em,
            ciclos_sem_resposta=excluded.ciclos_sem_resposta, criado_jira_em=excluded.criado_jira_em,
            atualizado_em=excluded.atualizado_em""",
        tuple(dados.values()),
    )
    return dados


def obter_card(card_key: str) -> dict[str, Any] | None:
    _tabela()
    return db.one("SELECT * FROM iris_cards WHERE card_key=?", (card_key,))


def marcar_assumido(
    card_key: str,
    *,
    app: str | None = None,
    titulo: str = "",
    labels: list[str] | None = None,
    epico: str | None = None,
    status_jira: str = "Tarefas pendentes",
    ordem_fila: int = 1,
    zeus_res: dict | None = None,
    plano: str = "",
    nota_odisseu: int = 0,
    odisseu_status: str = "assumido",
    criado_jira_em: str | None = None,
) -> dict[str, Any]:
    agora = time.time()
    prev = obter_card(card_key) or {}
    c_cnt = max(int(prev.get("comentarios_count") or 0), int(prev.get("comentario_assumido") or 0)) + (
        0 if prev.get("comentario_assumido") else 1
    )
    reg = registrar_card(
        card_key=card_key,
        epico=epico,
        app=app,
        titulo=titulo,
        labels=labels,
        status_jira=status_jira,
        ordem_fila=ordem_fila,
        zeus_decisao="aprovado",
        zeus_motivo=str((zeus_res or {}).get("motivo") or "Prioridade máxima confirmada pelo Zeus"),
        odisseu_status=odisseu_status,
        nota_odisseu=nota_odisseu,
        plano_uma_linha=plano,
        comentario_assumido=1,
        comentarios_count=c_cnt,
        assumido_em=prev.get("assumido_em") or agora,
        ciclos_sem_resposta=0,
        criado_jira_em=criado_jira_em,
    )
    panteao.registrar_acao(
        agente=AGENTE,
        tipo="card_assumido",
        alvo=card_key,
        severidade="baixa",
        detalhe=f"Card {card_key} ({app or '?'}) assumido com prioridade total pelo Odisseu · Zeus aprovado",
        acao_tomada=f"Comentário de assumido postado: {plano[:180]}",
        app=app,
        status="autocura",
    )
    return reg


def marcar_rebaixado(
    card_key: str,
    *,
    app: str | None = None,
    titulo: str = "",
    labels: list[str] | None = None,
    epico: str | None = None,
    status_jira: str = "Tarefas pendentes",
    ordem_fila: int = 0,
    zeus_res: dict | None = None,
    criado_jira_em: str | None = None,
) -> dict[str, Any]:
    agora = time.time()
    prev = obter_card(card_key) or {}
    c_cnt = int(prev.get("comentarios_count") or 0) + (0 if prev.get("comentario_rebaixado") else 1)
    motivo = str((zeus_res or {}).get("motivo") or "Rebaixado pelo Zeus por conflito crítico")
    reg = registrar_card(
        card_key=card_key,
        epico=epico,
        app=app,
        titulo=titulo,
        labels=labels,
        status_jira=status_jira,
        ordem_fila=ordem_fila,
        zeus_decisao="rebaixado",
        zeus_motivo=motivo,
        odisseu_status="rebaixado_zeus",
        comentario_rebaixado=1,
        comentarios_count=c_cnt,
        rebaixado_em=prev.get("rebaixado_em") or agora,
        ciclos_sem_resposta=0,
        criado_jira_em=criado_jira_em,
    )
    panteao.registrar_acao(
        agente=AGENTE,
        tipo="zeus_rebaixamento",
        alvo=card_key,
        severidade="alta",
        detalhe=motivo,
        acao_tomada=f"Zeus rebaixou prioridade de {card_key} e registrou justificativa no Jira",
        app=app,
        status="tratado",
    )
    return reg


def marcar_concluido(card_key: str, app: str | None = None, resumo: str = "") -> dict[str, Any]:
    agora = time.time()
    prev = obter_card(card_key) or {}
    c_cnt = int(prev.get("comentarios_count") or 0) + (0 if prev.get("comentario_concluido") else 1)
    reg = registrar_card(
        card_key=card_key,
        app=app,
        status_jira="Concluído",
        odisseu_status="concluido",
        comentario_concluido=1,
        comentarios_count=c_cnt,
        concluido_em=prev.get("concluido_em") or agora,
        ciclos_sem_resposta=0,
    )
    panteao.registrar_acao(
        agente=AGENTE,
        tipo="card_concluido",
        alvo=card_key,
        severidade="baixa",
        detalhe=f"Entrega concluída para {card_key} ({app or '?'})",
        acao_tomada=resumo[:240] or f"Concluído e reportado no Jira para Íris ({card_key})",
        app=app,
        status="autocura",
    )
    return reg


def listar_cards(*, incluir_epicos: bool = True, limit: int = 100) -> list[dict[str, Any]]:
    _tabela()
    sql = "SELECT * FROM iris_cards " + ("" if incluir_epicos else "WHERE eh_epico = 0 ") + "ORDER BY eh_epico DESC, ordem_fila ASC, atualizado_em DESC LIMIT ?"
    rows = db.query(sql, (max(1, min(int(limit), 500)),))
    for r in rows:
        try:
            r["labels_lista"] = json.loads(r.get("labels") or "[]")
        except Exception:
            r["labels_lista"] = []
    return rows


def coletar_saude() -> dict[str, Any]:
    _tabela()
    rows = listar_cards(incluir_epicos=True, limit=300)
    epicos = [r for r in rows if r.get("eh_epico")]
    cards = [r for r in rows if not r.get("eh_epico") and not saiu_da_fila(r)]
    ativos = [r for r in cards if str(r.get("status_jira") or "").lower() not in ("concluído", "concluido", "done")]
    concluidos = [r for r in cards if str(r.get("status_jira") or "").lower() in ("concluído", "concluido", "done") or r.get("odisseu_status") == "concluido"]
    aprov_zeus = [r for r in cards if r.get("zeus_decisao") == "aprovado"]
    reb_zeus = [r for r in cards if r.get("zeus_decisao") == "rebaixado"]
    assumidos = [r for r in cards if r.get("comentario_assumido")]
    com_resposta = [r for r in cards if r.get("comentario_assumido") or r.get("comentario_rebaixado")]
    sem_resposta_sla = [
        r for r in ativos
        if not (r.get("comentario_assumido") or r.get("comentario_rebaixado"))
        and r.get("odisseu_status") != "aguardando_fatia"
        and int(r.get("ciclos_sem_resposta") or 0) >= 1
    ]
    sem_app = [r for r in ativos if not r.get("app")]
    delegados = [r for r in ativos if r.get("odisseu_status") == "delegado"]

    tot_cards = len(cards)
    cobertura_sla_pct = round((len(ativos) - len(sem_resposta_sla)) / len(ativos) * 100, 1) if ativos else 100.0
    zeus_aprov_pct = round(len(aprov_zeus) / max(1, len(aprov_zeus) + len(reb_zeus)) * 100, 1) if (aprov_zeus or reb_zeus) else 100.0
    roteamento_pct = round((len(ativos) - len(sem_app)) / len(ativos) * 100, 1) if ativos else 100.0
    entrega_pct = round((len(assumidos) + len(concluidos)) / tot_cards * 100, 1) if tot_cards else 100.0

    apps_cobertas = sorted({str(r["app"]) for r in cards if r.get("app")})
    epico_principal = next((e for e in epicos if e.get("card_key") == EPICO_PADRAO), epicos[0] if epicos else None)

    return {
        "epico_padrao": EPICO_PADRAO,
        "epico": epico_principal,
        "epicos_total": len(epicos),
        "cards_total": tot_cards,
        "cards_ativos": len(ativos),
        "cards_concluidos": len(concluidos),
        "confirmados_zeus": len(aprov_zeus),
        "rebaixados_zeus": len(reb_zeus),
        "assumidos_odisseu": len(assumidos),
        "com_resposta": len(com_resposta),
        "sem_comentario_sla": len(sem_resposta_sla),
        "sem_app": len(sem_app),
        "delegados": len(delegados),
        "cobertura_sla_pct": cobertura_sla_pct,
        "zeus_aprovacao_pct": zeus_aprov_pct,
        "roteamento_app_pct": roteamento_pct,
        "taxa_entrega_pct": entrega_pct,
        "apps_cobertas": apps_cobertas,
        "fila_ordem": [r["card_key"] for r in ativos],
        "quando": time.time(),
    }


def slos_agente(saude: dict[str, Any] | None = None) -> dict[str, Any]:
    """4 métricas (SLOs) oficiais da 🌈 Íris."""
    s = saude or coletar_saude()
    sla_pct = float(s.get("cobertura_sla_pct", 100.0))
    sem_sla = int(s.get("sem_comentario_sla", 0))
    zeus_pct = float(s.get("zeus_aprovacao_pct", 100.0))
    rot_pct = float(s.get("roteamento_app_pct", 100.0))
    ent_pct = float(s.get("taxa_entrega_pct", 100.0))

    slos = [
        panteao.slo(
            "iris_sla_um_ciclo",
            "1. SLA <= 1 Ciclo (Odisseu/Zeus)",
            sla_pct,
            "%",
            "= 100%",
            sem_sla == 0,
            critica=(sem_sla >= 2),
            detalhe=f"{sem_sla} sem comentário após 1+ ciclo",
        ),
        panteao.slo(
            "iris_zeus_aprovacao",
            "2. Prioridade Confirmada (Zeus)",
            zeus_pct,
            "%",
            ">= 80%",
            zeus_pct >= 80.0,
            critica=(zeus_pct < 50.0),
            detalhe=f"{s['confirmados_zeus']} aprovados · {s['rebaixados_zeus']} rebaixados",
        ),
        panteao.slo(
            "iris_roteamento_app",
            "3. Label sdlc/<app>/pronto-para-ia",
            rot_pct,
            "%",
            "= 100%",
            int(s.get("sem_app", 0)) == 0,
            critica=(int(s.get("sem_app", 0)) >= 2),
            detalhe=f"{len(s.get('apps_cobertas') or [])} app(s) mapeada(s)",
        ),
        panteao.slo(
            "iris_taxa_entrega",
            "4. Fluxo Assumido / Entrega",
            ent_pct,
            "%",
            ">= 75%",
            ent_pct >= 75.0 or s.get("cards_total", 0) == 0,
            critica=(s.get("cards_total", 0) > 0 and ent_pct < 40.0),
            detalhe=f"{s['assumidos_odisseu']} assumidos · {s['cards_concluidos']} concluídos",
        ),
    ]
    return panteao.avaliar_slos(slos)


def metricas_controle() -> dict[str, Any]:
    base = panteao.metricas_agente(AGENTE)
    s = coletar_saude()
    return {
        **base,
        "cards_total": s["cards_total"],
        "cards_ativos": s["cards_ativos"],
        "cards_concluidos": s["cards_concluidos"],
        "confirmados_zeus": s["confirmados_zeus"],
        "rebaixados_zeus": s["rebaixados_zeus"],
        "assumidos_odisseu": s["assumidos_odisseu"],
        "sem_comentario_sla": s["sem_comentario_sla"],
        "cobertura_sla_pct": s["cobertura_sla_pct"],
        "zeus_aprovacao_pct": s["zeus_aprovacao_pct"],
        "roteamento_app_pct": s["roteamento_app_pct"],
        "taxa_entrega_pct": s["taxa_entrega_pct"],
    }


def rodar_ciclo(
    *,
    jira=None,
    acionar_odisseu: bool = True,
    pedir: Callable[..., dict] | None = None,
) -> dict[str, Any]:
    """Sincroniza cards `iris/prioridade-total` do Jira, confere Zeus e garante despacho em <= 1 ciclo do Odisseu."""
    if not _lock.acquire(blocking=False):
        return {"ok": False, "motivo": "íris já está em sincronização"}
    inicio = time.time()
    try:
        _tabela()
        panteao.marcar_passo(AGENTE, "varrendo_jira", "jira", f"Buscando épico {EPICO_PADRAO} e cards `{LABEL_PRIORIDADE}`...")
        if jira is None:
            jira = sdlc_agente._jira()
        buscar_fn = getattr(jira, "buscar_todos", None) or jira.buscar

        epicos_raw = buscar_fn(JQL_IRIS_EPICOS) or []
        cards_raw = buscar_fn(JQL_IRIS) or []

        epicos = [it for it in epicos_raw if eh_epico_iris(it) and eh_card_iris(it)]
        epico_keys = {str(e.get("key") or "").upper() for e in epicos} | {EPICO_PADRAO}

        for ep in epicos:
            ef = ep.get("fields") or {}
            registrar_card(
                card_key=str(ep.get("key")),
                epico=None,
                app=None,
                titulo=str(ef.get("summary") or ""),
                labels=list(ef.get("labels") or []),
                eh_epico=True,
                status_jira=str((ef.get("status") or {}).get("name") or "Tarefas pendentes"),
                ordem_fila=0,
                zeus_decisao="aprovado",
                zeus_motivo="Épico guarda-chuva da Íris",
                odisseu_status="guarda_chuva",
                criado_jira_em=ef.get("created"),
            )

        cards_filtrados = [it for it in cards_raw if eh_card_iris(it, epico_keys) and not eh_epico_iris(it)]
        cards_ord = ordenar_cards_iris(cards_filtrados)

        from . import odisseu_fatias
        abertos_iris = {str(it.get("key") or "?") for it in cards_raw}
        deps_extras: set[str] = set()
        for it in cards_ord:
            f_it = it.get("fields") or {}
            if odisseu_fatias.LABEL_FATIA in (f_it.get("labels") or []):
                m_dep = odisseu_fatias._DEPENDE_RE.search(sdlc.adf_to_text(f_it.get("description")) or "")
                if m_dep and m_dep.group(1) not in abertos_iris:
                    deps_extras.add(m_dep.group(1))
        if deps_extras:
            try:
                for d_it in buscar_fn(f"key in ({','.join(sorted(deps_extras))}) AND statusCategory != Done") or []:
                    if d_it.get("key"):
                        abertos_iris.add(str(d_it["key"]))
            except Exception:
                pass

        pendentes_despacho = 0
        for idx, it in enumerate(cards_ord, 1):
            key = str(it.get("key") or "?")
            f = it.get("fields") or {}
            lbs = list(f.get("labels") or [])
            parent_k = (f.get("parent") or {}).get("key")
            app_exec = extrair_app_execucao(lbs, parent_k)
            st_jira = str((f.get("status") or {}).get("name") or "Tarefas pendentes")
            prev = obter_card(key) or {}
            z = zeus.confirmar_prioridade_iris(it, app=app_exec)

            esperando_fatia = odisseu_fatias.espera_outra(it, abertos_iris)
            ja_resp = bool(prev.get("comentario_assumido") or prev.get("comentario_rebaixado"))
            if esperando_fatia:
                ciclos_sem = 0
            else:
                ciclos_sem = int(prev.get("ciclos_sem_resposta") or 0) + (0 if ja_resp else 1)
                if not ja_resp:
                    pendentes_despacho += 1

            st_prev = prev.get("odisseu_status")
            if esperando_fatia and not ja_resp:
                novo_od_st = "aguardando_fatia"
            elif not esperando_fatia and st_prev in (FORA_DA_FILA, "aguardando_fatia"):
                novo_od_st = "pendente"
            else:
                novo_od_st = None

            registrar_card(
                card_key=key,
                epico=parent_k or EPICO_PADRAO,
                app=app_exec,
                titulo=str(f.get("summary") or ""),
                labels=lbs,
                eh_epico=False,
                status_jira=st_jira,
                ordem_fila=idx,
                zeus_decisao=("rebaixado" if z.get("rebaixada") else "aprovado") if not prev.get("zeus_decisao") or prev.get("zeus_decisao") == "pendente" else prev.get("zeus_decisao"),
                zeus_motivo=z.get("motivo"),
                ciclos_sem_resposta=ciclos_sem,
                criado_jira_em=f.get("created"),
                odisseu_status=novo_od_st,
            )

        if cards_ord:       # busca vazia pode ser falha do Jira: não tira ninguém
            _tirar_da_fila({str(it.get("key") or "?") for it in cards_ord}, buscar_fn)

        despacho_odisseu = None
        if acionar_odisseu and pendentes_despacho > 0:
            from . import odisseu
            panteao.marcar_passo(AGENTE, "acionando_odisseu", "odisseu", f"Enviando {pendentes_despacho} card(s) para frente da fila do Odisseu...")
            kw = {"jira": jira}
            if pedir is not None:
                kw["pedir"] = pedir
            despacho_odisseu = odisseu.rodar_ciclo(**kw)

        try:
            from . import iris_metricas
            iris_metricas.calcular_maturidade_iris(forcar=True)
        except Exception:
            pass

        saude = coletar_saude()
        av = slos_agente(saude)
        fim = time.time()
        resumo = (
            f"{saude['cards_ativos']} ativo(s) · {saude['confirmados_zeus']} Zeus OK · "
            f"{saude['assumidos_odisseu']} assumidos · SLA {saude['cobertura_sla_pct']}%"
        )
        panteao.marcar_passo(AGENTE, "vigiando", "", resumo)
        return {
            "ok": True,
            "saude": saude,
            "slos": av["slos"],
            "nota_slos_pct": av["nota_slos_pct"],
            "fila_ordem": saude["fila_ordem"],
            "despacho_odisseu": despacho_odisseu,
            "duracao_s": round(fim - inicio, 1),
        }
    except Exception as e:
        panteao.marcar_passo(AGENTE, "erro", "jira", f"Erro ao sincronizar Íris: {str(e)[:200]}")
        audit.record(AGENTE, "ciclo_erro", status="erro", error=str(e)[:240])
        return {"ok": False, "error": str(e)[:300]}
    finally:
        _lock.release()


def reavaliar_card(card_key: str) -> dict[str, Any]:
    _tabela()
    db.execute(
        "UPDATE iris_cards SET comentario_assumido=0, comentario_rebaixado=0, "
        "zeus_decisao='pendente', odisseu_status='pendente', ciclos_sem_resposta=0 WHERE card_key=?",
        (card_key,),
    )
    db.execute("DELETE FROM odisseu_cards WHERE card_key=?", (card_key,))
    return {"ok": True, "card_key": card_key}


def diagnosticar_com_ia(*, pedir: Callable[..., dict] | None = None) -> dict[str, Any]:
    panteao.marcar_passo(AGENTE, "fila_ia", "iris", "Consultando LLM local (P2) sobre fila prioritária da Íris...")
    saude = coletar_saude()
    cards = listar_cards(incluir_epicos=False, limit=15)
    prompt = (
        "Você é a 🌈 Íris, mensageira externa do Panteão (Muse, no WhatsApp do Felipe). "
        "Você não commita código de produção: lê Jira/GitHub e acompanha cards `iris/prioridade-total` até a entrega.\n"
        "Analise o estado da fila prioritária abaixo e responda SOMENTE em JSON válido (pt-BR):\n"
        '{"diagnostico":"...", "acoes_imediatas":["..."], "delegar_n2":false, "tarefa_n2_titulo":"", "tarefa_n2_acao":""}\n\n'
        f"SAÚDE ÍRIS:\n{json.dumps(saude, ensure_ascii=False)}\n"
        f"CARDS PRIORITÁRIOS:\n{json.dumps([{k: c.get(k) for k in ('card_key','app','status_jira','zeus_decisao','odisseu_status','nota_odisseu','plano_uma_linha')} for c in cards], ensure_ascii=False)}\n"
    )
    fn = pedir or (lambda p, t: panteao.pedir_llm(AGENTE, p, t, prioridade=PRIORIDADE))
    resp = fn(prompt, "diagnóstico fila Íris")
    if not resp.get("ok"):
        panteao.marcar_passo(AGENTE, "vigiando", "", f"Falha IA: {resp.get('error', '?')}")
        return {"ok": False, "error": resp.get("error")}
    dados = atlas._extrair_json(resp.get("response", ""))
    if not isinstance(dados, dict):
        dados = {"diagnostico": str(resp.get("response", ""))[:400], "acoes_imediatas": []}
    diag = {
        "quando": time.time(),
        "modelo": resp.get("model"),
        "task_id": resp.get("task_id"),
        "diagnostico": str(dados.get("diagnostico") or "")[:400],
        "acoes_imediatas": [str(x)[:200] for x in (dados.get("acoes_imediatas") or [])[:5]],
    }
    db.kv_set(f"{AGENTE}_diagnostico", diag)
    did = None
    if dados.get("delegar_n2") and dados.get("tarefa_n2_titulo"):
        d = atlas.criar_delegacao(
            alvo="iris:prioridade",
            titulo=str(dados["tarefa_n2_titulo"]),
            acao_pedida=str(dados.get("tarefa_n2_acao") or diag["diagnostico"]),
            contexto=diag["diagnostico"],
            prioridade="alta",
            origem=AGENTE,
        )
        did = d["delegacao_id"]
    panteao.registrar_acao(
        agente=AGENTE,
        tipo="diagnostico_ia",
        alvo="iris_fila",
        severidade="baixa",
        detalhe=diag["diagnostico"][:300],
        acao_tomada="Diagnóstico da fila prioritária da Íris gerado via LLM",
        modelo=resp.get("model"),
        task_id=resp.get("task_id"),
        delegacao_id=did,
        status="delegado" if did else "tratado",
    )
    panteao.marcar_passo(AGENTE, "vigiando", "", "Diagnóstico da Íris concluído")
    return {"ok": True, **diag}


def estado_completo() -> dict[str, Any]:
    _tabela()
    est = db.kv_get(f"{AGENTE}_estado") or {}
    est.setdefault("etapa", "vigiando")
    est["pausado"] = panteao.pausado(AGENTE)
    est["prioridade"] = PRIORIDADE
    est["worker_ativo"] = bool(_worker is not None and _worker.is_alive())

    saude = coletar_saude()
    av = slos_agente(saude)
    cards = listar_cards(incluir_epicos=False, limit=50)
    epicos = [r for r in listar_cards(incluir_epicos=True, limit=20) if r.get("eh_epico")]
    mc = metricas_controle()

    mat = None
    try:
        from . import iris_metricas
        mat = iris_metricas.obter_maturidade_iris_salva()
    except Exception:
        mat = None

    return {
        "meta": META_IRIS,
        "estado": est,
        "saude": saude,
        "slos": av["slos"],
        "nota_slos_pct": av["nota_slos_pct"],
        "metricas": mc,
        "epico": saude.get("epico"),
        "epicos": epicos,
        "cards": cards,
        "fila_prioritaria": [c for c in cards if str(c.get("status_jira") or "").lower() not in ("concluído", "concluido", "done")],
        "maturidade": mat,
        "acoes": db.query("SELECT * FROM panteao_acoes WHERE agente = ? ORDER BY atualizado_em DESC LIMIT 40", (AGENTE,)),
        "delegacoes": atlas.listar_delegacoes(limit=30, origem=AGENTE),
        "diagnostico_ia": db.kv_get(f"{AGENTE}_diagnostico") or {},
        "ao_vivo": panteao.fila_ao_vivo(AGENTE),
        "passos": list(reversed((db.kv_get(f"{AGENTE}_passos") or [])[-20:])),
    }


def start_worker(intervalo: int = INTERVALO_PADRAO) -> threading.Thread | None:
    global _worker
    if not ativo():
        return None
    if _worker is not None and _worker.is_alive():
        return _worker

    def _laco():
        time.sleep(30)
        while True:
            try:
                if not panteao.pausado(AGENTE):
                    rodar_ciclo(acionar_odisseu=False)
            except Exception as e:
                log.warning("Íris erro no ciclo: %s", e, exc_info=True)
            time.sleep(max(60, int(intervalo)))

    _worker = threading.Thread(target=_laco, name="iris-agente", daemon=True)
    _worker.start()
    return _worker
