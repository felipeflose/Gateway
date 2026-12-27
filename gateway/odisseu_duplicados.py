"""Card repetido é assunto do Odisseu (Felipe, 24/12/2026): fica o mais novo, os outros perdem pronto-para-ia."""
import re

from sdlc.sdlc import adf_to_text

SPEC = re.compile(r"Spec completa:\s*(\S+\.md)")


def _num(issue):
    return int(issue["key"].split("-")[1])


def limpar(jira, issues):
    grupos = {}
    for issue in issues:
        f = issue["fields"]
        if "pronto-para-ia" not in f.get("labels", []) or f["status"]["statusCategory"]["key"] != "new":
            continue
        m = SPEC.search(adf_to_text(f.get("description")) or "")
        if not m:
            continue
        chave = (re.sub(r"^\[[^\]]*\]\s*", "", f["summary"]), m[1])
        grupos.setdefault(chave, []).append(issue)
    fora = set()
    for grupo in grupos.values():
        fica = max(grupo, key=_num)
        for issue in grupo:
            if issue is fica:
                continue
            jira.tirar_label(issue["key"], "pronto-para-ia")
            jira.comentar(issue["key"], f"Odisseu: repetido de {fica['key']}.")
            fora.add(issue["key"])
    return [i for i in issues if i["key"] not in fora]
