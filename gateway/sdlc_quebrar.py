import json, re, sys
from pathlib import Path

NIVEIS = ["junior", "pleno", "senior"]
GESTOR = "phi4:14b"


def _nivel(txt):
    t = (txt or "pleno").strip().lower().replace("ú", "u").replace("ê", "e")
    return t if t in NIVEIS else "pleno"


def tarefas(spec_md):
    if "\n## Tarefas" not in spec_md:
        return []
    bloco = spec_md.split("\n## Tarefas", 1)[1]
    bloco = re.split(r"\n## (?!#)", bloco, maxsplit=1)[0]
    lista = []
    for cab, corpo in re.findall(r"^### (T\d+ — .+?)\n(.*?)(?=^### T\d+ — |\Z)", bloco, flags=re.M | re.S):
        def campo(nome):
            # Case-insensitive para aceitar ARQUIVOS, Arquivos, arquivos, etc.
            m = re.search(rf"\*\*{nome}:\*\*\s*(.+)", corpo, flags=re.IGNORECASE)
            val = m.group(1).strip() if m else ""
            # Remove backticks se houver (comando de teste)
            if val.startswith("`") and val.endswith("`"):
                val = val[1:-1]
            return val
        lista.append({"titulo": cab.strip(), "nivel": _nivel(campo("Nível")), "arquivos": campo("Arquivos"),
                      "aceite": campo("Aceite"), "corpo": corpo.strip()})
    return lista


def descricao(t, spec_path):
    return "\n".join([f"**Spec:** card", f"**ACEITE:** {t['aceite']}", f"**ARQUIVOS:** {t['arquivos']}",
                      f"**NÍVEL:** {t['nivel']}", f"**PEDIDO:** {t['titulo']}", "", t["corpo"], "",
                      f"Spec completa: {spec_path}"])


def conferir(t, pedir):
    prompt = ("Você é o gestor do time de modelos. Níveis: junior = só copia um bloco de código pronto, 1 arquivo, "
              "até 40 linhas; pleno = escreve o código com assinaturas e teste prontos, até 2 arquivos; "
              "senior = lógica nova, até 3 arquivos.\n"
              f"Tarefa (nível pedido: {t['nivel']}):\n{t['corpo'][:4000]}\n\n"
              "Responda só uma palavra: junior, pleno ou senior.")
    try:
        from . import arena_prometeu
        gestor = (arena_prometeu.armas_por_nivel("senior", (GESTOR,)) or [GESTOR])[0]
        r = (pedir(gestor, prompt, 0.1) or "").strip().lower().replace("ú", "u").replace("ê", "e")
    except Exception:
        r = ""
    achado = next((n for n in NIVEIS if n in r), t["nivel"])
    return NIVEIS[max(NIVEIS.index(achado), NIVEIS.index(t["nivel"]))]


def criar_cards(app, epico, spec_path, jira, pedir):
    cards = []
    for t in tarefas(Path(spec_path).read_text()):
        t["nivel"] = conferir(t, pedir)
        key = jira.criar(epico, f"[{app}] {t['titulo']}", descricao(t, spec_path), ["sdlc", app, "pronto-para-ia"])
        cards.append({"key": key, "titulo": t["titulo"], "nivel": t["nivel"]})
    return cards


def principal(argv):
    from . import sdlc_agente, sdlc_parte
    app, epico, spec_path = argv[:3]
    r = criar_cards(app, epico, spec_path, sdlc_agente._jira(), sdlc_parte.pedir)
    print(json.dumps(r, ensure_ascii=False))
    return r


if __name__ == "__main__":
    principal(sys.argv[1:])
