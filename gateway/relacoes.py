"""Quem depende de quem entre os agentes, e para quê. Cada relação cita o trecho do código que a sustenta."""
from __future__ import annotations

from . import panteao, playbooks, semideuses

# serviço que todo agente usa: (serviço, quem presta, prova)
DE_TODOS = (
    ("llm", "prometeu", "ai_queue.py:prometeu.llm_para_fila"),
    ("fila", "cerbero", "cerbero.py:def destravar_fila"),
    ("prioridade", "zeus", "ai_queue.py:zeus.ajustar"),
    ("banco", "demeter", "demeter.py:def coletar_saude"),
)


def agentes() -> list[str]:
    return list(dict.fromkeys([*panteao.PANTEAO, *semideuses.SEMIDEUSES, "olimpo", "iris", "hercules", "iolau"]))


def mapa() -> list[dict]:
    linhas = [(a, para, servico, prova) for servico, para, prova in DE_TODOS for a in agentes()]
    linhas += [(a, "hestia", "disco", "cerbero.py:hestia.garantir_espaco_para_arma") for a in ("prometeu", "cerbero")]
    linhas += [(a, "odisseu", "card", "semideuses.py:odisseu.auditar_card") for a in semideuses.SEMIDEUSES]
    linhas += [("olimpo", a, "orquestracao", "olimpo.py:cerbero.estado_completo") for a in panteao.PANTEAO]
    linhas += [(a, v["n2_id"], "escalonamento", "panteao.py:n2_id") for a, v in panteao.PANTEAO.items()]
    for a in playbooks.AGENTES_PLAYBOOK:      # o manual "semideus" é o mesmo para todos os semideuses
        for quem in (semideuses.SEMIDEUSES if a == "semideus" else (a,)):
            linhas.append((quem, "asclepio", "manual", "cura.py:def asclepio"))
    linhas += [("asclepio", "palamedes", "confirmacao", "cura.py:def palamedes"),
               ("asclepio", "mentor", "execucao", "cura.py:def mentor")]
    return [{"de": de_, "para": para, "servico": servico, "prova": prova}
            for de_, para, servico, prova in linhas if de_ != para]


def de(agente: str) -> list[dict]:
    return [{"com": r["para"], "servico": r["servico"]} for r in mapa() if r["de"] == agente]
