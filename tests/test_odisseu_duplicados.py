"""Card repetido é assunto do Odisseu (Felipe, 24/12/2026): fica o mais novo, os outros perdem pronto-para-ia."""
from gateway import odisseu_duplicados as d


class Jira:
    def __init__(self):
        self.tiradas, self.comentarios = [], []

    def tirar_label(self, key, label):
        self.tiradas.append((key, label))

    def comentar(self, key, texto):
        self.comentarios.append((key, texto))


def card(n, titulo="T1 — Talos mede o calor", app="gateway", spec="/x/talos-calor-1-medir.md", labels=("pronto-para-ia",), status="new"):
    texto = f"**O QUE:** algo\nSpec completa: {spec}" if spec else "**O QUE:** algo"
    desc = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": t}]} for t in texto.split("\n")]}
    return {"key": f"KAN-{n}", "fields": {"summary": f"[{app}] {titulo}", "description": desc, "labels": list(labels),
                                          "status": {"statusCategory": {"key": status}}}}


def test_fica_o_mais_novo_mesmo_de_outra_app():
    j = Jira()
    r = d.limpar(j, [card(3335), card(3339), card(3337, app="mac-mini")])
    assert [c["key"] for c in r] == ["KAN-3339"]
    assert sorted(j.tiradas) == [("KAN-3335", "pronto-para-ia"), ("KAN-3337", "pronto-para-ia")]
    assert sorted(k for k, _ in j.comentarios) == ["KAN-3335", "KAN-3337"]
    assert all("KAN-3339" in t for _, t in j.comentarios)


def test_nao_mexe_no_que_nao_e_repetido():
    j = Jira()
    todos = [card(1), card(2, titulo="T1 — Outra"), card(3, spec="/x/outra.md"), card(4, spec=None), card(5, spec=None),
             card(6, labels=()), card(7, status="indeterminate")]
    assert d.limpar(j, todos) == todos and j.tiradas == [] and j.comentarios == []


def test_o_numero_vale_como_numero():
    j = Jira()
    assert [c["key"] for c in d.limpar(j, [card(1000), card(999)])] == ["KAN-1000"]
