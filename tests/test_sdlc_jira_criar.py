from gateway import sdlc, sdlc_agente


def test_criar_pela_api_rest_e_o_card_volta_legivel():
    j = sdlc_agente.Jira()
    pedidos = []
    j._req = lambda metodo, caminho, corpo=None: pedidos.append((metodo, caminho, corpo)) or {"key": "KAN-77"}
    desc = "**Spec:** card\n**Aceite:** `python3 -c 'import a'`\n**Arquivos:** a.py\n\n**O QUE:** algo"
    assert j.criar("KAN-9", "[app1] T1", desc, ["sdlc", "app1", "pronto-para-ia"]) == "KAN-77"
    (metodo, caminho, corpo), = pedidos
    assert (metodo, caminho) == ("POST", "/rest/api/3/issue")
    f = corpo["fields"]
    assert f["project"] == {"key": "KAN"} and f["issuetype"] == {"name": "Tarefa"} and f["parent"] == {"key": "KAN-9"}
    assert f["summary"] == "[app1] T1" and f["labels"] == ["sdlc", "app1", "pronto-para-ia"]
    assert f["description"]["type"] == "doc" and f["description"]["version"] == 1
    assert len(f["description"]["content"]) == 4                     # linha vazia não vira parágrafo
    card, = sdlc.cards_prontos(buscar=lambda jql: [{"key": "KAN-77", "fields": {"labels": f["labels"], "description": f["description"]}}])
    assert (card["app"], card["spec"], card["aceite"], card["arquivos"]) == ("app1", "card", "python3 -c 'import a'", ["a.py"])


def test_os_outros_metodos_continuam_la():
    j = sdlc_agente.Jira()
    pedidos = []
    j._req = lambda metodo, caminho, corpo=None: pedidos.append((metodo, caminho, corpo)) or {}
    j.tirar_label("KAN-1", "pronto-para-ia")
    assert pedidos == [("PUT", "/rest/api/3/issue/KAN-1", {"update": {"labels": [{"remove": "pronto-para-ia"}]}})]
    for m in ("mover", "comentar", "tirar_label", "criar", "_req"):
        assert callable(getattr(sdlc_agente.Jira, m))
