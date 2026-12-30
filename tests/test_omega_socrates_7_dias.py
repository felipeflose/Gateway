"""Taxa de cobrança resolvida em N1 olha 7 dias (Felipe, 29/12/2026), não o histórico inteiro."""
import time

from gateway import db, maturidade_agentes


def _cobranca(i, status, dias):
    db.execute("INSERT INTO socrates_interrogatorios(interrogatorio_id, kpi_id, kpi_nome, alvo_agente, veredito, "
               "pergunta_socrates, status, criado_em) VALUES(?,?,?,?,?,?,?,?)",
               (i, "k", "k", "olimpo", "RUIM", "?", status, time.time() - dias * 86400))


def test_cobranca_velha_sai_da_taxa_de_n1():
    _cobranca("velha", "aberto", 8)
    _cobranca("nova", "resolvido_n1", 1)
    for agente, nome in (("olimpo", "Resoluções N1 nas cobranças do Sócrates"),
                         ("socrates", "Cobranças resolvidas já em N1/bom sem escalar ao N2")):
        r = maturidade_agentes.calcular_maturidade_agente(agente, forcar=True, persistir=False)
        assert next(m for m in r["metricas"] if m["nome"] == nome)["valor"] == "100.0% (1/1)"
