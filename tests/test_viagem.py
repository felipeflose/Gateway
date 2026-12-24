from gateway import db, viagem


def _i(chave, status, tipo="Tarefa", labels=()):
    return {"key": chave, "fields": {"issuetype": {"name": tipo}, "status": {"name": status}, "labels": list(labels)}}


ISSUES = [_i("E", "Em andamento", "Epic"), _i("A", "Tarefas pendentes"), _i("B", "Tarefas pendentes"),
          _i("C", "Em andamento", labels=["sdlc", "ilha-itaca"]), _i("D", "Em andamento"), _i("F", "Em análise"),
          _i("G", "Concluído", labels=["ilha-casa"])]


def test_cada_card_na_sua_ilha():
    exe = [{"key": "D", "status": "falhou"}, {"key": "C", "status": "falhou"}, {"key": "C", "status": "aprovado"}]
    assert viagem.onde(ISSUES, {"B"}, exe, set()) == {"A": "itaca", "B": "troia", "C": "polifemo", "D": "circe",
                                                      "F": "trinacia", "G": "casa"}
    assert viagem.onde(ISSUES, set(), [], {"A"})["A"] == "trinacia"


def test_rotulo_so_muda_quando_precisa_e_quem_se_mexe_vai_primeiro():
    enviados = []

    class J:
        def _req(self, metodo, caminho, corpo):
            enviados.append((caminho.split("/")[-1].split("?")[0], corpo["update"]["labels"]))

    lugares = viagem.onde(ISSUES, set(), [], set())
    assert viagem.marcar(ISSUES, lugares, J(), lote=2) == 2
    assert enviados == [("F", [{"add": "ilha-trinacia"}]), ("C", [{"remove": "ilha-itaca"}, {"add": "ilha-polifemo"}])]
    enviados.clear()
    viagem.marcar(ISSUES, lugares, J())
    assert "G" not in [k for k, _ in enviados]


def test_metricas_contam_tempo_so_do_que_foi_visto_mudar():
    db.kv_set("viagem_cards", {})
    db.kv_set("viagem_trocas", [])
    viagem.anotar({"A": "polifemo"}, agora=1000)
    viagem.anotar({"A": "circe"}, agora=4600)           # entrada em Polifemo desconhecida: sem tempo
    viagem.anotar({"A": "trinacia"}, agora=11800)       # 2 h em Circe, visto do começo ao fim
    m = viagem.metricas(agora=11800 + 7201)
    por = {x["ilha"]: x for x in m["ilhas"]}
    assert por["polifemo"]["tempo_medio_h"] is None and por["polifemo"]["sairam_24h"] == 1
    assert por["circe"]["tempo_medio_h"] == 2.0 and por["circe"]["entraram_7d"] == 1
    assert por["trinacia"]["agora"] == 1 and por["trinacia"]["ficaram"] == 1
    assert m["total"] == 1 and m["erro_pct"] == 0
