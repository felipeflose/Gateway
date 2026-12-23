"""Sócrates mais questionador: não repete a frase, volta quando piora, aprofunda e cobra a prova."""
from gateway import db, socrates


def _kpi(valor="50%", meta=">= 90%", veredito="RUIM"):
    return {"kpi_id": "t:kpi", "kpi_nome": "KPI de teste", "alvo_agente": "atlas", "app": None,
            "valor": valor, "meta": meta, "ok": False, "veredito_obj": veredito}


def _ciclo(kpi, status="cobrado_n2", acao="reiniciou o worker"):
    foto = {"kpis": [kpi], "total_kpis": 1, "bons": 0, "atencao": 0, "ruins": 1, "nota_kpis_pct": 0.0}
    r = socrates.rodar_ciclo(kpis_override=foto, usar_llm=False,
                             executar_olimpo=lambda k, p: {"status": status, "acao_n1": acao})
    return [i["pergunta_socrates"] for i in r["interrogatorios"]]


def _envelhecer(segundos):
    db.execute("UPDATE socrates_interrogatorios SET criado_em = criado_em - ?", (segundos,))


def test_nao_repete_sem_novidade():
    assert len(_ciclo(_kpi())) == 1
    assert _ciclo(_kpi()) == []
    assert _ciclo(_kpi("49%")) == []      # oscilação pequena não é novidade


def test_volta_na_hora_quando_piora():
    _ciclo(_kpi("50%"))
    [p] = _ciclo(_kpi("30%"))
    assert "piorou" in p and "50%" in p and "30%" in p


def test_piora_respeita_o_sentido_da_meta():
    _ciclo(_kpi("20", meta="<= 5"))
    assert _ciclo(_kpi("10", meta="<= 5")) == []      # melhorou
    [p] = _ciclo(_kpi("40", meta="<= 5"))
    assert "piorou" in p


def test_depois_da_espera_aprofunda():
    _ciclo(_kpi())
    _envelhecer(socrates.REPETIR_APOS_S + 1)
    [p] = _ciclo(_kpi())
    assert "reiniciou o worker" in p and "não funcionou" in p and "diferente" in p


def test_resolvido_tem_que_provar():
    _ciclo(_kpi(), status="resolvido_n1")
    assert _ciclo(_kpi()) == []                       # dá tempo de o número mexer
    _envelhecer(socrates.PROVA_APOS_S + 1)
    [p] = _ciclo(_kpi())
    assert "resolvido" in p and "prova" in p.lower()


def test_em_andamento_volta_antes_para_a_cadeia_subir():
    _ciclo(_kpi(), status="em_esteira")
    _envelhecer(socrates.ANDAMENTO_APOS_S + 1)
    assert len(_ciclo(_kpi())) == 1
