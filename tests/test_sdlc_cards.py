from gateway import sdlc

def _issue(key, labels, desc):
    return {"key": key, "fields": {"labels": labels, "description": desc}}

def test_cards_le_campos_e_aponta_o_que_falta():
    d = ("**Pedido:** \"x\"\n**Spec:** docs/specs/KAN-9.md\n**Aceite:** `pytest -q tests/t.py`\n"
         "**Arquivos:** app/x.py (novo), tests/t.py")
    cs = sdlc.cards_prontos(buscar=lambda jql: [_issue("KAN-9", ["sdlc", "investigador", "pronto-para-ia"], d),
                                                 _issue("KAN-8", ["sdlc", "falador", "pronto-para-ia"], "sem nada")])
    assert cs[0].pop("descricao") == d   # Parte 22: o card guarda a descrição
    assert cs[0].pop("nivel", "pleno") == "pleno"   # Parte 35: sem campo Nível, pleno
    assert cs[0] == {"key": "KAN-9", "app": "investigador", "spec": "docs/specs/KAN-9.md",
                     "aceite": "pytest -q tests/t.py", "arquivos": ["app/x.py", "tests/t.py"], "pedido": "\"x\""}
    assert cs[1]["key"] == "KAN-8" and "falta" in cs[1]["erro"]
