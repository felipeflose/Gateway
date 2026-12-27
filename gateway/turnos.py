"""Turnos do Mac: de dia (seg-sex, 06:30 às 18:30) a prioridade das tarefas é ajustada."""
import time

CARDS_DE_DIA = 1


def de_dia(agora=None):
    t = time.localtime(time.time() if agora is None else agora)
    return t.tm_wday < 5 and 390 <= t.tm_hour * 60 + t.tm_min < 1110


def prioridade(app, categoria, prio, agora=None):
    if not de_dia(agora):
        return prio
    if categoria == "sdlc":
        return max(prio, 3)
    if app == "investigador" and prio > 2:
        return 2
    return prio
