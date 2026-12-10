import json
from types import SimpleNamespace

from gateway import sdlc, sdlc_jira_mcp, sdlc_quebrar

SPEC = '''# Tema
Texto do todo.

## Tarefas

### T1 — função triplo
**Nível:** júnior
**Arquivos:** calc.py
**Aceite:** `python3 -c 'import calc; assert calc.triplo(2) == 6'`
Acrescente no fim de calc.py:
    def triplo(x):
        return x * 3

### T2 — rota nova
**Nível:** Sênior
**Arquivos:** api.py, rotas.py
**Aceite:** `pytest -q`
Lógica nova.

## Depois
fim
'''


def test_le_as_tarefas_da_spec():
    t = sdlc_quebrar.tarefas(SPEC)
    assert [x["titulo"] for x in t] == ["T1 — função triplo", "T2 — rota nova"]
    assert t[0]["nivel"] == "junior" and t[1]["nivel"] == "senior" and t[1]["arquivos"] == "api.py, rotas.py"
    assert "def triplo(x):" in t[0]["corpo"] and "fim" not in t[1]["corpo"]
    assert sdlc_quebrar.tarefas("# sem tarefas") == []


def test_gestor_so_sobe_o_nivel():
    t = {"nivel": "pleno", "corpo": "x"}
    assert sdlc_quebrar.conferir(t, lambda m, p, temp: "Júnior") == "pleno"
    assert sdlc_quebrar.conferir(t, lambda m, p, temp: "senior, é grande") == "senior"
    assert sdlc_quebrar.conferir(t, lambda m, p, temp: 1 / 0) == "pleno"


def test_cria_um_card_por_tarefa_que_a_esteira_entende(tmp_path):
    (tmp_path / "s.md").write_text(SPEC)
    criados = []

    class J:
        def criar(self, epico, titulo, descricao, labels):
            criados.append((epico, titulo, descricao, labels))
            return f"KAN-{100 + len(criados)}"

    vistos = []
    pedir = lambda m, p, t: vistos.append(m) or "junior"
    r = sdlc_quebrar.criar_cards("demo", "KAN-1", tmp_path / "s.md", J(), pedir)
    assert [c["key"] for c in r] == ["KAN-101", "KAN-102"] and r[1]["nivel"] == "senior"
    assert vistos == ["phi4:14b", "phi4:14b"]
    epico, titulo, desc, labels = criados[0]
    assert epico == "KAN-1" and titulo == "[demo] T1 — função triplo" and labels == ["sdlc", "demo", "pronto-para-ia"]
    issue = {"key": "KAN-101", "fields": {"labels": labels, "description": desc}}
    c = sdlc.cards_prontos(buscar=lambda jql: [issue])[0]
    assert c["spec"] == "card" and c["arquivos"] == ["calc.py"] and c["aceite"].startswith("python3 -c")
    assert c["nivel"] == "junior" and "def triplo(x):" in c["descricao"]
