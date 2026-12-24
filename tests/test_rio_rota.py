from gateway import controle, limentino, sdlc_agente


def test_rota_conta_e_guarda(monkeypatch):
    chamadas = []

    class J:
        def buscar_todos(self, jql, max_total=0):
            chamadas.append((jql, max_total))
            return [{"fields": {"issuetype": {"name": "Epic"}, "status": {"name": "Concluído"}}}]

    monkeypatch.setattr(sdlc_agente, "_jira", J)
    monkeypatch.setattr(limentino, "status", lambda: {"dev": {"ligado": True}})
    controle._rio.update(em=0.0, dados=None)
    assert controle.rio_do_jano("x")["epicos"] == 1
    r = controle.rio_do_jano("x")
    assert r["ambientes"]["dev"]["ligado"] and len(r["metricas"]["ilhas"]) == 6
    assert chamadas == [("project = KAN", 10000)]
