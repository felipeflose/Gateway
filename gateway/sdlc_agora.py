import time
from . import db

ETAPAS = ["card", "coder", "testes", "tech_lead", "pronto", "falhou"]

def marcar(app, alvo, spec, etapa, modelo="", volta=0, nota="", porque=""):
    agora = {"app": app, "alvo": alvo, "spec": spec, "etapa": etapa, "modelo": modelo, "volta": volta,
             "nota": nota, "quando": time.time(), "porque": porque}
    db.kv_set("sdlc_agora", agora)
    db.kv_set("sdlc_passos", ((db.kv_get("sdlc_passos") or []) + [agora])[-30:])
    return agora

def vivo(app, alvo, spec, pedir, lider):
    volta = {"n": 0, "ultimo": ""}

    def embrulhado(modelo, prompt, temperatura=0.2, **_):
        if modelo == lider and volta["n"] > 0:
            marcar(app, alvo, spec, "tech_lead", modelo, volta["n"], porque="os testes passaram; o tech lead confere com a spec")
            return pedir(modelo, prompt, temperatura)
        volta["n"] += 1
        if volta["n"] == 1:
            porque = "primeiro da escada"
        elif modelo == volta["ultimo"]:
            porque = "a volta anterior falhou; tenta de novo com outra temperatura"
        else:
            porque = f"subiu de {volta['ultimo']} para {modelo}: o anterior falhou"
        volta["ultimo"] = modelo
        marcar(app, alvo, spec, "coder", modelo, volta["n"], porque=porque)
        r = pedir(modelo, prompt, temperatura)
        marcar(app, alvo, spec, "testes", modelo, volta["n"], porque="a resposta chegou; os testes da spec decidem")
        return r
    return embrulhado
