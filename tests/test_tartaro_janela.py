"""Contador de ocorrência do Tártaro olha 7 dias (Felipe, 29/12/2026); o que está aberto continua contando."""
import time

from gateway import tartaro, tartaro_metricas


def _por_nome():
    tartaro_metricas.limpar_cache()
    r = tartaro_metricas.calcular_metricas_tartaro(forcar=True, persistir=False, incluir_metricas=True)
    return {m["nome"]: m for m in r["metricas"]}


def _falhar(gb, dias):
    tartaro.registrar_erro(origem="core", erro_bruto=f"SSD com {gb} GB: faxina do SSD falhou", agente="hestia",
                           capturar_infra=False, criado_em=time.time() - dias * 86400)


def test_ocorrencia_com_mais_de_7_dias_sai_da_conta_mas_o_aberto_fica():
    _falhar(2, 8)
    m = _por_nome()
    assert m["Total de erros ssd_disco no Tártaro"]["valor"] == "0"
    assert m["Erros em aberto no Tártaro"]["valor"] == "1"
    _falhar(1, 1)
    assert _por_nome()["Total de erros ssd_disco no Tártaro"]["valor"] == "1"


def test_consulta_que_ja_diz_o_seu_periodo_nao_e_cortada_pela_janela():
    _falhar(2, 20)
    sql = "SELECT COUNT(*) FROM tartaro_erros WHERE atualizado_em >= ?"
    assert tartaro_metricas._q1(sql, (time.time() - 30 * 86400,)) == 1


def test_campo_preenchido_nunca_passa_de_100_por_cento():
    for gb, dias in ((2, 20), (3, 20), (4, 1)):
        _falhar(gb, dias)
    tartaro_metricas.limpar_cache()
    r = tartaro_metricas.calcular_metricas_tartaro(forcar=True, persistir=False, incluir_metricas=True)
    pcts = [float(str(m["valor"]).rstrip("%")) for m in r["metricas"] if "preenchid" in m["nome"] and str(m["valor"]).endswith("%")]
    assert pcts and max(pcts) <= 100.0
