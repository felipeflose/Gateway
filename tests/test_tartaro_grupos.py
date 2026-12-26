from gateway.tartaro_grupos import agrupar, assinatura

AGORA = 1_000_000_000.0
HORA = 3600


def _erro(motivo, horas=1, n=1, agente="hestia", categoria="ssd_disco", delegacao=None):
    quando = AGORA - horas * HORA
    return {"motivo": motivo, "ocorrencias": n, "agente": agente, "categoria_erro": categoria,
            "criado_em": quando - HORA, "atualizado_em": quando, "delegacao_id": delegacao}


def test_assinatura_tira_o_que_varia():
    assert assinatura("SSD cheio:  5.2 GB livres (tarefa ai_9f3c)") == "ssd cheio: # gb livres (tarefa #"
    assert assinatura("SSD cheio: 7 GB livres (tarefa ai_11aa)") == "ssd cheio: # gb livres (tarefa #"
    assert assinatura(None) == ""
    assert len(assinatura("x" * 500)) == 120


def test_mesma_causa_vira_um_grupo_com_contador():
    g = agrupar([_erro("SSD cheio: 5 GB", horas=1, n=40), _erro("SSD cheio: 6 GB", horas=3, n=22, delegacao="d1")], AGORA)
    assert len(g) == 1
    assert g[0] == {"categoria": "ssd_disco", "agente": "hestia", "causa": "ssd cheio: # gb", "total_24h": 62, "total_7d": 62,
                    "primeira": AGORA - 4 * HORA, "ultima": AGORA - HORA, "tem_delegacao": True}


def test_causas_diferentes_nao_se_misturam():
    g = agrupar([_erro("SSD cheio"), _erro("SSD cheio", agente="atlas"), _erro("SSD cheio", categoria="timeout"), _erro("fila parada")], AGORA)
    assert len(g) == 4
    assert all(x["tem_delegacao"] is False for x in g)


def test_janelas_de_24h_e_7_dias():
    g = agrupar([_erro("a", horas=1, n=2), _erro("a", horas=48, n=5), _erro("a", horas=24 * 8, n=9)], AGORA)
    assert (g[0]["total_24h"], g[0]["total_7d"]) == (2, 7)
    assert g[0]["primeira"] == AGORA - (24 * 8 + 1) * HORA


def test_ordem_e_lista_vazia_e_nao_muda_a_entrada():
    erros = [_erro("b", n=1), _erro("a", n=1), _erro("c", n=9)]
    copia = [dict(e) for e in erros]
    assert [x["causa"] for x in agrupar(erros, AGORA)] == ["c", "a", "b"]
    assert erros == copia
    assert agrupar([], AGORA) == []
