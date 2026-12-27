"""Zeus dá a prioridade na fila de IA (Felipe, 18/12/2026).

"quem dá a prioridade é o Zeus: ele valida se aquele tem prioridade, usando como base as reclamações do Sócrates
e os erros no Tártaro". Quem está com mais problema passa na frente para se consertar, mas com freio: se as
tarefas dele continuam falhando, o Zeus para de adiantar, para um agente quebrado não ocupar a fila.

Regras (número menor = mais prioridade, de 0 a 5):
- placar do agente nas últimas 24 h = reclamações do Sócrates ainda abertas (veredito diferente de OK)
  + erros abertos no Tártaro, pesados pela gravidade (crítica 3, alta 2, média 1, baixa 0,5) e pelas ocorrências;
- os 3 maiores placares (com pelo menos PISO pontos) sobem 2 degraus; os outros com PISO ou mais sobem 1;
- freio: se metade ou mais das últimas tarefas do agente (6 h, no mínimo 4) falhou, não sobe nada;
- segundo freio: quem já tem NA_FILA tarefas esperando não é adiantado de novo (a fila não tem fim de espera,
  e um agente que manda muitas de uma vez não pode passar a esteira o tempo todo);
- o Zeus nunca leva ninguém ao 0 (fica para o operador) e nunca rebaixa.
- exceção (22/12/2026): agente que pediu e foi aprovado (zeus_pedido) vai ao -1, na frente de todos, sem freio.
"""
from __future__ import annotations

import json
import re
import threading
import time

from . import db, zeus_pedido

LABEL_IRIS_PRIORIDADE = "iris/prioridade-total"
_PERIGO_IRIS_RE = re.compile(
    r"(rm\s+-rf|rm\s+-fr|git\s+push|git\s+reset\s+--hard|sudo\b|mkfs\b|dd\s+if=|curl\b.*\|\s*(?:ba)?sh)",
    re.I,
)

PISO = 20          # pontos mínimos para o Zeus adiantar
TOPO = 3           # quantos sobem 2 degraus
FREIO = 0.5        # fração de falhas que corta o adiantamento
MIN_FREIO = 4      # tarefas mínimas para o freio valer
VALIDADE_S = 60    # o placar é refeito a cada minuto
NA_FILA = 2        # tarefas já esperando a partir das quais o Zeus não adianta mais
PEDIDO = -1        # quem pediu e foi aprovado: na frente até do 0

PESO = {"critica": 3.0, "alta": 2.0, "media": 1.0, "baixa": 0.5}
APELIDOS = {"sdlc": "atlas", "prometeu_arena": "prometeu", "garimpo": "prometeu", "ficha_tecnica": "prometeu",
            "model_cards": "prometeu", "provas_codigo": "prometeu", "perseu": "investigador", "orfeu": "falador"}
# Processos críticos do dono na fila de IA (Felipe, 26/12/2026: "o investigador é muito importante").
PRIORITARIOS = {"investigador": 1}
# Falhas de infraestrutura/modo calor não são defeito do agente: não acionam o freio do Zeus contra ele.
_ERRO_INFRA = ("ollama fora do ar", "connection refused", "modo calor")


def eh_erro_infra(erro: str | None) -> bool:
    low = (erro or "").lower()
    return any(tok in low for tok in _ERRO_INFRA)

_lock = threading.Lock()
_cache: dict = {"em": 0.0, "placar": {}}


def agente_de(app: str | None, category: str | None, caller: str | None) -> str:
    """Mesmo nome que o Sócrates e o Tártaro usam para o agente."""
    nome = (caller or "").strip().lower() or (category or "").strip().lower() or (app or "").strip().lower()
    return APELIDOS.get(nome, nome)


def _juntar(d: dict) -> dict:
    out: dict = {}
    for a, v in d.items():
        k = APELIDOS.get(a, a)
        out[k] = out.get(k, 0) + v
    return out


def calcular(reclamacoes: dict[str, int], erros: dict[str, float], falhas: dict[str, tuple[int, int]]) -> dict:
    """Placar de cada agente e quantos degraus ele sobe. Função pura (os testes usam)."""
    reclamacoes, erros = _juntar(reclamacoes), _juntar(erros)
    pontos = {a: reclamacoes.get(a, 0) + erros.get(a, 0.0) for a in {*reclamacoes, *erros}}
    fila = sorted((a for a, p in pontos.items() if p >= PISO), key=lambda a: -pontos[a])
    out = {}
    for i, a in enumerate(fila):
        tot, ruins = falhas.get(a, (0, 0))
        freado = tot >= MIN_FREIO and ruins / tot >= FREIO
        out[a] = {"pontos": round(pontos[a]), "reclamacoes": reclamacoes.get(a, 0), "erros": round(erros.get(a, 0.0)),
                  "sobe": 0 if freado else (2 if i < TOPO else 1), "freado": freado,
                  "falhas": f"{ruins}/{tot}" if tot else None}
    return out


def _ler_placar() -> dict:
    desde = time.time() - 86400
    rec = {r["a"]: int(r["n"]) for r in db.query(
        "SELECT alvo_agente a, COUNT(*) n FROM socrates_interrogatorios WHERE veredito<>'OK' "
        "AND status NOT LIKE 'resolvido%' AND criado_em>? GROUP BY alvo_agente", (desde,))}
    err: dict[str, float] = {}
    for r in db.query("SELECT agente a, severidade s, SUM(ocorrencias) n FROM tartaro_erros WHERE status='aberto' "
                      "AND atualizado_em>? AND agente IS NOT NULL GROUP BY agente, severidade", (desde,)):
        err[r["a"]] = err.get(r["a"], 0.0) + PESO.get(r["s"], 1.0) * float(r["n"] or 0)
    falhas: dict[str, tuple[int, int]] = {}
    for r in db.query("SELECT t.app, t.category, io.meta, t.status, t.error FROM ai_tasks t JOIN ai_task_io io USING(task_id) "
                      "WHERE t.created_at>? AND t.status IN ('completed','failed')", (time.time() - 6 * 3600,)):
        if r["status"] == "failed" and eh_erro_infra(r.get("error")):
            continue
        try:
            caller = (json.loads(r["meta"] or "{}") or {}).get("caller")
        except Exception:
            caller = None
        a = agente_de(r["app"], r["category"], caller)
        tot, ruins = falhas.get(a, (0, 0))
        falhas[a] = (tot + 1, ruins + (r["status"] == "failed"))
    return calcular(rec, err, falhas)


def placar() -> dict:
    with _lock:
        if time.time() - _cache["em"] > VALIDADE_S:
            try:
                _cache["placar"] = _ler_placar()
            except Exception:
                pass  # sem placar o Zeus não mexe; a fila nunca para por causa dele
            _cache["em"] = time.time()
        return _cache["placar"]


def decidir(prio: int, info: dict | None, esperando: int = 0) -> int:
    if not info or not info.get("sobe") or prio <= 1 or esperando >= NA_FILA:
        return prio
    return max(1, prio - int(info["sobe"]))


def ajustar(app: str, category: str, caller: str | None, prio: int) -> tuple[int, dict | None]:
    """Prioridade depois do Zeus e o motivo (vai para a tarefa, o painel mostra)."""
    agente = agente_de(app, category, caller)
    pedido = zeus_pedido.vigente(agente)
    if pedido:       # o agente pediu e foi aprovado (Felipe, 22/12/2026): prioridade máxima, passa por todos
        return PEDIDO, {"agente": agente, "antes": prio, "depois": PEDIDO,
                        "motivo": f"pediu prioridade: {pedido['motivo'][:200]}"}
    info = placar().get(agente)
    teto_prio = PRIORITARIOS.get(agente)
    if not info:
        if teto_prio is not None and prio > teto_prio:
            return teto_prio, {"agente": agente, "antes": prio, "depois": teto_prio,
                               "motivo": f"processo prioritário ({agente})"}
        return prio, None
    try:
        esperando = int((db.one("SELECT COUNT(*) n FROM ai_tasks WHERE status='queued' AND app=? AND category=?",
                                (app, category)) or {}).get("n") or 0)
    except Exception:
        esperando = NA_FILA  # na dúvida, não adianta
    nova = decidir(prio, info, esperando)
    if teto_prio is not None and nova > teto_prio:
        nova = teto_prio
        motivo = f"processo prioritário ({agente}); {info['reclamacoes']} reclamações do Sócrates e {info['erros']} pontos de erro no Tártaro"
        return nova, {"agente": agente, "antes": prio, "depois": nova, "motivo": motivo}
    motivo = (f"{info['reclamacoes']} reclamações do Sócrates e {info['erros']} pontos de erro no Tártaro")
    if info["freado"]:
        motivo += f"; não adiantou porque {info['falhas']} tarefas recentes falharam"
    elif info["sobe"] and nova == prio and esperando >= NA_FILA:
        motivo += f"; não adiantou porque já tem {esperando} esperando"
    return nova, {"agente": agente, "antes": prio, "depois": nova, "motivo": motivo}


SEGURA_S = 3600    # modelo sem provas fica no SSD até 1 h depois do último pedido com prioridade


def libera_download(app: str | None, category: str | None, caller: str | None) -> bool:
    """Felipe, 22/12/2026: modelo sem as 6 provas só baixa se o Zeus der prioridade a quem pede. O Prometeu sempre pode
    (é para testar). Sem placar nenhum o Zeus não opina: a fila nunca para por causa dele."""
    p, agente = placar(), agente_de(app, category, caller)
    return not p or agente == "prometeu" or bool((p.get(agente) or {}).get("sobe"))


def segura_no_ssd(model: str) -> bool:
    """Alguém com prioridade usou ou pediu este modelo na última hora?"""
    p, base = placar(), model.split(":latest")[0]
    for r in db.query("SELECT t.app, t.category, io.meta FROM ai_tasks t LEFT JOIN ai_task_io io USING(task_id) "
                      "WHERE t.model IN (?, ?) AND COALESCE(t.finished_at, t.created_at)>?",
                      (base, f"{base}:latest", time.time() - SEGURA_S)):
        try:
            caller = (json.loads(r["meta"] or "{}") or {}).get("caller")
        except (ValueError, AttributeError):
            caller = None
        agente = agente_de(r["app"], r["category"], caller)
        if agente != "prometeu" and (p.get(agente) or {}).get("sobe"):
            return True
    return False


def confirmar_prioridade_iris(
    issue: dict,
    *,
    app: str | None = None,
    seguranca: dict | None = None,
    mem: dict | None = None,
    slos: list[dict] | None = None,
    disco_saude: dict | None = None,
) -> dict:
    """Confirma prioridade máxima de card da Íris (`iris/prioridade-total`).

    Regra:
      - Todo card com `iris/prioridade-total` já nasce aprovado como prioridade máxima (pedido do Felipe via Íris).
      - Zeus só rebaixa se houver conflito crítico de segurança ou SLO crítico estourado, registrando o motivo.
    """
    from . import egide, hestia, macmem, sdlc

    key = str(issue.get("key") or "?")
    fields = issue.get("fields") or {}
    labels = [str(x).strip().lower() for x in (fields.get("labels") or [])]
    parent_key = str((fields.get("parent") or {}).get("key") or "").upper()
    eh_iris = (LABEL_IRIS_PRIORIDADE in labels) or (parent_key == "KAN-2397")
    desc = sdlc.adf_to_text(fields.get("description"))
    titulo = str(fields.get("summary") or "")

    # 1. Conflito crítico de segurança (no próprio card ou na postura ativa da Égide)
    if _PERIGO_IRIS_RE.search(f"{titulo}\n{desc}"):
        motivo = "Conflito crítico de segurança detectado no comando/especificação do card."
        return {
            "card_key": key,
            "app": app,
            "eh_iris": eh_iris,
            "aprovada": False,
            "rebaixada": True,
            "motivo_tipo": "conflito_seguranca",
            "motivo": motivo,
            "prioridade_fila": 4,
            "comentario_zeus": f"⚡ [Zeus] Prioridade máxima de `{LABEL_IRIS_PRIORIDADE}` rebaixada (segurança).\nMotivo: {motivo}",
            "verificado_em": time.time(),
        }

    seg = seguranca if seguranca is not None else egide.coletar_saude()
    seg_alertas: list[str] = []
    if int(seg.get("segredos_ativos") or 0) > 0:
        seg_alertas.append(f"{seg['segredos_ativos']} segredo(s) exposto(s)")
    if int(seg.get("portas_publicas") or 0) > 0:
        seg_alertas.append(f"{seg['portas_publicas']} porta(s) pública(s) aberta(s)")
    if int(seg.get("criticas_altas") or 0) > 0:
        seg_alertas.append(f"{seg['criticas_altas']} vulnerabilidade(s) crítica(s)/alta(s)")
    if seg_alertas:
        motivo = "Conflito crítico de segurança na Égide: " + ", ".join(seg_alertas) + "."
        return {
            "card_key": key,
            "app": app,
            "eh_iris": eh_iris,
            "aprovada": False,
            "rebaixada": True,
            "motivo_tipo": "conflito_seguranca",
            "motivo": motivo,
            "prioridade_fila": 4,
            "comentario_zeus": f"⚡ [Zeus] Prioridade máxima de `{LABEL_IRIS_PRIORIDADE}` rebaixada (segurança).\nMotivo: {motivo}",
            "verificado_em": time.time(),
        }

    # 2. SLO crítico estourado (RAM crítica do macOS, SSD < 10 GB, fila colapsada < 50% ou SLO crítico explícito)
    slo_alertas: list[str] = []
    mem_st = mem if mem is not None else macmem.estado()
    if int(mem_st.get("nivel") or 1) >= macmem.CRITICO:
        slo_alertas.append(f"RAM crítica (nível {mem_st.get('nivel')}, livre {mem_st.get('livre_gb', '?')} GB)")

    ssd_st = disco_saude if disco_saude is not None else hestia.coletar_saude()
    ssd_gb = ssd_st.get("ssd_livre_gb")
    if ssd_gb is not None and float(ssd_gb) < 10.0:
        slo_alertas.append(f"SSD crítico ({float(ssd_gb):.1f} GB livres < 10 GB)")

    if slos is not None:
        for s in slos:
            if not s.get("ok") and str(s.get("severidade") or "").lower() == "critica":
                slo_alertas.append(f"SLO {s.get('nome', s.get('id', 'critico'))}={s.get('valor')}{s.get('unidade', '')}")
    else:
        try:
            r24 = db.one(
                "SELECT COUNT(*) AS tot, SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) AS ok "
                "FROM ai_tasks WHERE created_at >= ? AND status IN ('completed', 'failed')",
                (time.time() - 86400,),
            ) or {}
            tot24 = int(r24.get("tot") or 0)
            ok24 = int(r24.get("ok") or 0)
            if tot24 >= 10 and (ok24 / tot24) < 0.5:
                slo_alertas.append(f"SLO taxa de sucesso da Fila de IA estourado ({round(ok24 / tot24 * 100, 1)}% < 50%)")
        except Exception:
            pass

    if slo_alertas:
        motivo = "SLO crítico estourado: " + "; ".join(slo_alertas) + "."
        return {
            "card_key": key,
            "app": app,
            "eh_iris": eh_iris,
            "aprovada": False,
            "rebaixada": True,
            "motivo_tipo": "slo_estourado",
            "motivo": motivo,
            "prioridade_fila": 4,
            "comentario_zeus": f"⚡ [Zeus] Prioridade máxima de `{LABEL_IRIS_PRIORIDADE}` rebaixada (SLO estourado).\nMotivo: {motivo}",
            "verificado_em": time.time(),
        }

    motivo_ok = "Prioridade máxima confirmada pelo Zeus (pedido do Felipe via Íris; segurança e SLOs sem conflito)."
    return {
        "card_key": key,
        "app": app,
        "eh_iris": eh_iris,
        "aprovada": True,
        "rebaixada": False,
        "motivo_tipo": "aprovado_iris",
        "motivo": motivo_ok,
        "prioridade_fila": 0,
        "comentario_zeus": "",
        "verificado_em": time.time(),
    }
