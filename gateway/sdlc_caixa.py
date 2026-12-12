import hashlib, os
from pathlib import Path

def pendentes(apps, feitas):
    pendentes = []
    for a in apps:
        m = a.get("manifest") or {}
        s = m.get("sdlc") or {}
        epico = m.get("jira_epic") or ""
        if not s.get("pasta") or not epico:
            continue
        caixa = Path(os.path.expanduser(s["pasta"])) / "docs" / "specs" / "esteira"
        if not caixa.is_dir():
            continue
        for c in sorted(caixa.glob("*.md")):
            ass = f"{a['name']}:{c.name}:" + hashlib.sha1(c.read_bytes()).hexdigest()[:12]
            if ass not in feitas:
                pendentes.append({"app": a["name"], "epico": epico, "caminho": str(c), "assinatura": ass})
    return pendentes

def rodar(apps, feitas, criar):
    novas = list(feitas)
    res = []
    for p in pendentes(apps, feitas):
        try:
            cards = criar(p["app"], p["epico"], p["caminho"])
            novas.append(p["assinatura"])
            res.append({"app": p["app"], "spec": Path(p["caminho"]).name, "cards": [c["key"] for c in cards], "erro": ""})
        except Exception as e:
            res.append({"app": p["app"], "spec": Path(p["caminho"]).name, "cards": [], "erro": str(e)})
    return (novas, res)

def passar(jira, apps=None, criar=None):
    from . import db, registry, sdlc_quebrar, sdlc_parte
    if apps is None:
        apps = registry.all_apps()
    if criar is None:
        criar = lambda app, epico, caminho: sdlc_quebrar.criar_cards(app, epico, caminho, jira, sdlc_parte.pedir)
    feitas = db.kv_get("sdlc_specs_feitas") or []
    novas, res = rodar(apps, feitas, criar)
    db.kv_set("sdlc_specs_feitas", novas)
    if res:
        db.kv_set("sdlc_caixa_ultima", res)
    return res
