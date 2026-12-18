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
"""
from __future__ import annotations

import threading
import time

from . import db

PISO = 20          # pontos mínimos para o Zeus adiantar
TOPO = 3           # quantos sobem 2 degraus
FREIO = 0.5        # fração de falhas que corta o adiantamento
MIN_FREIO = 4      # tarefas mínimas para o freio valer
VALIDADE_S = 60    # o placar é refeito a cada minuto
NA_FILA = 2        # tarefas já esperando a partir das quais o Zeus não adianta mais

PESO = {"critica": 3.0, "alta": 2.0, "media": 1.0, "baixa": 0.5}
APELIDOS = {"sdlc": "atlas", "prometeu_arena": "prometeu", "garimpo": "prometeu", "ficha_tecnica": "prometeu",
            "model_cards": "prometeu", "provas_codigo": "prometeu", "perseu": "investigador", "orfeu": "falador"}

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
    for r in db.query("SELECT t.app, t.category, io.meta, t.status FROM ai_tasks t JOIN ai_task_io io USING(task_id) "
                      "WHERE t.created_at>? AND t.status IN ('completed','failed')", (time.time() - 6 * 3600,)):
        try:
            import json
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
    info = placar().get(agente)
    if not info:
        return prio, None
    try:
        esperando = int((db.one("SELECT COUNT(*) n FROM ai_tasks WHERE status='queued' AND app=? AND category=?",
                                (app, category)) or {}).get("n") or 0)
    except Exception:
        esperando = NA_FILA  # na dúvida, não adianta
    nova = decidir(prio, info, esperando)
    motivo = (f"{info['reclamacoes']} reclamações do Sócrates e {info['erros']} pontos de erro no Tártaro")
    if info["freado"]:
        motivo += f"; não adiantou porque {info['falhas']} tarefas recentes falharam"
    elif info["sobe"] and nova == prio and esperando >= NA_FILA:
        motivo += f"; não adiantou porque já tem {esperando} esperando"
    return nova, {"agente": agente, "antes": prio, "depois": nova, "motivo": motivo}
