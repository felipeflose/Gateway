from gateway import rio


def _i(tipo, status):
    return {"fields": {"issuetype": {"name": tipo}, "status": {"name": status}}}


def test_conta_epicos_cards_e_entregas():
    issues = [_i("Epic", "Tarefas pendentes"), _i("Epic", "Em andamento"),
              _i("Tarefa", "Tarefas pendentes"), _i("Tarefa", "Em andamento"), _i("Tarefa", "Em análise"),
              _i("Bug", "Concluído"), _i("Tarefa", "Concluído")]
    hist = [{"status": "promovido"}, {"status": "revertido"}, {"status": "promovido"}]
    exe = [{"key": "A", "status": "falhou"}, {"key": "A", "status": "falhou_suite"}, {"key": "B", "status": "aprovado"}]
    assert rio.contar(issues, hist, 3, exe) == {"refinados": 3, "com_erro": 1,
        "epicos": 2, "cards": 5, "a_fazer": 1, "dev": 2, "feitos": 2,
                                        "qa": 3, "prod": 2, "recusadas": 1}


def test_vazio():
    assert rio.contar([], []) == {"refinados": 0, "com_erro": 0, "epicos": 0, "cards": 0, "a_fazer": 0, "dev": 0, "feitos": 0,
                                  "qa": 0, "prod": 0, "recusadas": 0}
