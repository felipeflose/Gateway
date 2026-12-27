"""Zeus dá a prioridade: quem tem mais reclamação e erro passa na frente, com freio."""
from gateway import zeus


def test_mais_problema_passa_na_frente_e_o_freio_segura_quem_falha():
    rec = {"prometeu": 2000, "atlas": 300, "cerbero": 250, "hestia": 100, "argos": 5}
    err = {"atlas": 400.0, "hestia": 50.0, "hermes": 30.0}
    placar = zeus.calcular(rec, err, {"cerbero": (10, 6), "hermes": (3, 3)})
    assert placar["prometeu"]["sobe"] == 2 and placar["atlas"]["sobe"] == 2
    assert placar["cerbero"]["freado"] and placar["cerbero"]["sobe"] == 0   # 6 de 10 falharam
    assert placar["hestia"]["sobe"] == 1                                    # fora do top 3
    assert placar["hermes"]["sobe"] == 1                                    # 3 tarefas: freio não vale ainda
    assert "argos" not in placar                                            # abaixo do piso


def test_zeus_nunca_leva_ao_zero_nem_rebaixa():
    assert zeus.decidir(5, {"sobe": 2}) == 3
    assert zeus.decidir(2, {"sobe": 2}) == 1
    assert zeus.decidir(0, {"sobe": 2}) == 0
    assert zeus.decidir(4, {"sobe": 0}) == 4
    assert zeus.decidir(4, None) == 4
    assert zeus.decidir(5, {"sobe": 2}, esperando=2) == 5               # já tem 2 esperando: não adianta mais


def test_nomes_do_tartaro_e_do_socrates_se_juntam():
    placar = zeus.calcular({"atlas": 10}, {"sdlc": 15.0, "orfeu": 30.0}, {})
    assert placar["atlas"]["pontos"] == 25 and placar["falador"]["pontos"] == 30


def test_nome_do_agente_igual_ao_do_tartaro():
    assert zeus.agente_de("admin", "sdlc", None) == "atlas"
    assert zeus.agente_de("gateway", "prometeu_arena", "prometeu_arena") == "prometeu"
    assert zeus.agente_de("investigador", "investigador", None) == "investigador"
    assert zeus.agente_de("falador", "sdlc", None) == "atlas"
    assert zeus.agente_de("admin", "socrates", "socrates") == "socrates"


def test_submit_usa_o_zeus(monkeypatch):
    import inspect
    from gateway import ai_queue
    assert "zeus.ajustar(" in inspect.getsource(ai_queue.AIQueue.submit)


def test_investigador_tem_prioridade_no_zeus(monkeypatch):
    monkeypatch.setattr(zeus, "placar", lambda: {})
    monkeypatch.setattr(zeus.zeus_pedido, "vigente", lambda a: None)
    prio, dec = zeus.ajustar("investigador", "investigador", "perseu", 4)
    assert prio == 1 and dec is not None and dec["antes"] == 4 and dec["depois"] == 1


def test_erro_infra_nao_aciona_freio_do_zeus():
    assert zeus.eh_erro_infra("Ollama fora do ar (Connection refused); abortando download falso")
    assert zeus.eh_erro_infra("modo calor ativo")
    assert not zeus.eh_erro_infra("timeout na geração")


def test_fila_inicia_pausada_quando_modo_calor_ativo(monkeypatch):
    from gateway import ai_queue, talos_calor
    monkeypatch.setattr(talos_calor, "ativo", lambda: True)
    q = ai_queue.AIQueue(start_worker=False)
    try:
        assert q._paused is True and q._ollama_closed is True
    finally:
        q._http.close()
