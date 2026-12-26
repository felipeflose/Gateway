from gateway import db, viagem


def _i(chave, status, tipo="Tarefa", labels=()):
    return {"key": chave, "fields": {"issuetype": {"name": tipo}, "status": {"name": status}, "labels": list(labels)}}


ISSUES = [_i("E", "Em andamento", "Epic"), _i("A", "Tarefas pendentes"), _i("B", "Tarefas pendentes"),
          _i("C", "Em andamento", labels=["sdlc", "ilha-itaca"]), _i("D", "Em andamento"), _i("F", "Em análise"),
          _i("G", "Concluído", labels=["ilha-casa"])]


def test_cada_card_na_sua_ilha():
    assert viagem.onde(ISSUES, {"B"}, {"D"}, set()) == {"A": "itaca", "B": "troia", "C": "polifemo", "D": "circe",
                                                      "F": "trinacia", "G": "elisios"}
    assert viagem.onde(ISSUES, set(), set(), {"A"})["A"] == "trinacia"


def test_marca_e_ilha_data_hora_e_quem_se_mexe_vai_primeiro():
    enviados = []

    class J:
        def _req(self, metodo, caminho, corpo):
            enviados.append((caminho.split("/")[-1].split("?")[0], corpo["update"]["labels"]))

    lugares = viagem.onde(ISSUES, set(), set(), set())
    desde = {k: 1_798_100_000 for k in lugares}
    f, c = viagem.rotulo("trinacia", 1_798_100_000), viagem.rotulo("polifemo", 1_798_100_000)
    assert f.startswith("trinacia_2026-12-24_") and " " not in f
    assert viagem.marcar(ISSUES, lugares, J(), desde, lote=2) == 2
    assert enviados == [("F", [{"add": f}]), ("C", [{"remove": "ilha-itaca"}, {"add": c}])]
    ja = [_i("C", "Em andamento", labels=["sdlc", c])]
    enviados.clear()
    assert viagem.marcar(ja, {"C": "polifemo"}, J(), desde) == 0 and not enviados


def test_commit_vai_no_comentario_de_quem_chega_no_qa():
    ditos = []

    class J:
        def comentar(self, chave, texto):
            ditos.append(texto)

    viagem.contar_no_card([("A", "polifemo", "trinacia", None)], {}, J(), commits={"A": "abcdef123456"})
    assert ditos == ["🚢 Saiu de Polifemo e chegou em Trinácia. Commit abcdef12."]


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


def _c(texto, quando="2026-12-24T11:00:00.000-0300"):
    return {"created": quando, "body": {"type": "doc", "content": [{"type": "codeBlock", "content": [{"type": "text", "text": texto}]}]}}


def test_o_erro_e_o_que_o_atlas_disse_ate_a_esteira_aprovar():
    atlas = _c("🏛️ [Atlas · P0] Corrigir indentação")
    assert viagem.erro_do_atlas([atlas]) == {"texto": "Corrigir indentação", "quando": "2026-12-24T11:00:00.000-0300"}
    assert viagem.erro_do_atlas([_c("Esteira: falhou. Motivo: x"), atlas])["texto"] == "Corrigir indentação"
    assert viagem.erro_do_atlas([_c("Esteira: aprovado em 2 volta(s)."), atlas]) is None       # mais novo primeiro
    assert viagem.erro_do_atlas([_c("🚪 Jano: passou no QA e foi para a prod."), atlas]) is None
    assert viagem.erro_do_atlas([_c("qualquer coisa")]) is None


def test_le_os_comentarios_so_dos_cards_mexidos():
    db.kv_set("viagem_erros", {"VELHO": {"texto": "a", "quando": "x"}, "RESOLVIDO": {"texto": "b", "quando": "x"}})
    pedidos = []

    class J:
        def buscar_todos(self, jql, max_total=0):
            pedidos.append(jql)
            return [{"key": "NOVO"}, {"key": "RESOLVIDO"}]

        def _req(self, metodo, caminho, corpo=None):
            texto = "🏛️ [Atlas · P0] quebrou" if "NOVO" in caminho else "Esteira: aprovado em 1 volta(s)."
            return {"comments": [_c(texto)]}

    erros = viagem.ler_atlas(J())
    assert set(erros) == {"VELHO", "NOVO"} and erros["NOVO"]["texto"] == "quebrou"
    assert "updated >= -" in pedidos[0]


def test_comenta_no_card_cada_mudanca_de_ilha():
    db.kv_set("viagem_cards", {})
    db.kv_set("viagem_trocas", [])
    assert viagem.anotar({"A": "polifemo"}, agora=1000) == []          # primeira olhada: nada a contar
    assert viagem.anotar({"A": "circe"}, agora=4600) == [("A", "polifemo", "circe", None)]
    trocas = viagem.anotar({"A": "polifemo"}, agora=12400)
    ditos = []

    class J:
        def comentar(self, chave, texto):
            ditos.append((chave, texto))

    assert viagem.contar_no_card(trocas, {"A": {"texto": "quebrou"}}, J()) == 1
    assert ditos == [("A", "🚢 Saiu de Circe depois de 2h10 e chegou em Polifemo.")]
    ditos.clear()
    viagem.contar_no_card([("B", "polifemo", "circe", 300)], {"B": {"texto": "quebrou o teste"}}, J())
    assert ditos == [("B", "🚢 Saiu de Polifemo depois de 0h05 e chegou em Circe. O Atlas apontou: quebrou o teste")]


def test_os_eventos_saem_dos_logs_em_ordem(monkeypatch):
    from gateway import jano_guardiao
    db.kv_set("sdlc_execucoes", [{"key": "KAN-1", "status": "falhou", "fim": 30}, {"key": "KAN-2", "status": "aprovado", "fim": 10},
                                 {"key": "KAN-3", "status": "infra_adiada", "fim": 50}])
    db.kv_set("viagem_trocas", [["itaca", "troia", None, 5, "KAN-9"], ["a", "b", None, 6]])   # linha velha sem card
    monkeypatch.setattr(jano_guardiao, "historico", lambda: [
        {"quando": 20, "ramo": "esteira/KAN-2", "status": "promovido"}, {"quando": 40, "ramo": "claude/x", "status": "conflito"}])
    ev = viagem.eventos()
    assert [(e["card"], e["de"], e["para"]) for e in ev] == [
        ("KAN-9", "itaca", "troia"), ("KAN-2", "polifemo", "trinacia"), ("KAN-2", "trinacia", "elisios"),
        ("KAN-1", "polifemo", "circe"), ("claude/x", "trinacia", "circe")]
    assert ev[1]["quem"] == "esteira aprovou" and len(viagem.eventos(limite=2)) == 2


def test_o_card_novo_nasce_em_itaca_e_vai_para_a_animacao(monkeypatch):
    from gateway import jano_guardiao
    monkeypatch.setattr(jano_guardiao, "historico", lambda: [])
    db.kv_set("sdlc_execucoes", [])
    db.kv_set("viagem_cards", {})
    db.kv_set("viagem_trocas", [])
    viagem.anotar({"A": "troia"}, agora=1000)                       # primeira olhada: ninguém nasceu agora
    viagem.anotar({"A": "troia", "B": "itaca"}, agora=2000)
    assert [(e["card"], e["de"], e["para"]) for e in viagem.eventos()] == [("B", "", "itaca")]
    assert viagem.itaca() == {"agora": 1, "nascidos": 2, "elisios": 0, "cila": 0, "hades": 0}


def test_concluido_vai_para_os_elisios_e_quem_falha_demais_para_cila_e_hades():
    com_erro = {"A", "B", "C", "D"}
    i = lambda chave, falhas, *labels: viagem.ilha("Tarefas pendentes", chave, set(), com_erro, set(), list(labels), falhas)
    assert viagem.ilha("Concluído", "A", set(), com_erro, set()) == "elisios"
    assert (i("A", 1), i("B", 2), i("C", 4), i("D", 8, "pronto-para-ia")) == ("circe", "cila", "hades", "cila")
    assert i("Z", 0, "hades") == "hades"


def test_trocar_o_nome_do_concluido_nao_gera_mudanca():
    db.kv_set("viagem_cards", {"A": ["casa", 10, False]})
    db.kv_set("viagem_trocas", [])
    assert viagem.anotar({"A": "elisios"}, agora=2000) == []
