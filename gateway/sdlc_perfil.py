import time
import json
from . import db, sdlc_selo

MAX_AVISOS = 8
MAX_PERFIL_DB = 40


def perfil(modelo):
    perfis = db.kv_get("sdlc_perfis", {})
    return perfis.get(modelo, {"avisos": []})

def avisar(modelo, aviso, prova):
    perfis = db.kv_get("sdlc_perfis", {})
    if modelo not in perfis:
        perfis[modelo] = {"avisos": []}
    avisos = perfis[modelo]["avisos"]
    if any(a["aviso"] == aviso for a in avisos):
        return
    avisos.append({"aviso": aviso, "prova": prova, "quando": time.time()})
    perfis[modelo]["avisos"] = avisos[-MAX_PERFIL_DB:]
    db.kv_set("sdlc_perfis", perfis)

def tirar(modelo, aviso):
    perfis = db.kv_get("sdlc_perfis", {})
    if modelo in perfis:
        perfis[modelo]["avisos"] = [a for a in perfis[modelo]["avisos"] if a["aviso"] != aviso]
        db.kv_set("sdlc_perfis", perfis)

def texto(modelo):
    avisos = perfil(modelo)["avisos"][-MAX_AVISOS:]
    if not avisos:
        return ""
    return f"\n--- Perfil de {modelo} (erros que você já cometeu; não repita) ---\n" + "\n".join(f"- {str(a.get('aviso') or '')[:200]}\n" for a in avisos)

def estilo(texto_da_parte):
    if sdlc_selo.copiado(texto_da_parte):
        return "copiado"
    if len(texto_da_parte) > 6000:
        return "livre-grande"
    return "livre"

def cli():
    import sys
    if sys.argv[1] == "ver":
        print(json.dumps(db.kv_get("sdlc_perfis", {})))
    elif sys.argv[1] == "avisar":
        avisar(sys.argv[2], sys.argv[3], sys.argv[4])
    elif sys.argv[1] == "tirar":
        tirar(sys.argv[2], sys.argv[3])

if __name__ == "__main__":
    cli()
