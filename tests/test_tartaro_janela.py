"""Contador de ocorrência do Tártaro olha 30 dias; o que está aberto continua contando, por mais velho que seja."""
import time

from gateway import tartaro, tartaro_metricas


def _por_nome():
    tartaro_metricas.limpar_cache()
    r = tartaro_metricas.calcular_metricas_tartaro(forcar=True, persistir=False, incluir_metricas=True)
    return {m["nome"]: m for m in r["metricas"]}


def test_ocorrencia_com_mais_de_30_dias_sai_da_conta_mas_o_aberto_fica():
    tartaro.registrar_erro(origem="core", erro_bruto="SSD com 2 GB: faxina do SSD falhou", agente="hestia",
                           capturar_infra=False, criado_em=time.time() - 45 * 86400)
    m = _por_nome()
    assert m["Total de erros ssd_disco no Tártaro"]["valor"] == "0"
    assert m["Erros em aberto no Tártaro"]["valor"] == "1"

    tartaro.registrar_erro(origem="core", erro_bruto="SSD com 1 GB: faxina do SSD falhou", agente="hestia", capturar_infra=False)
    assert _por_nome()["Total de erros ssd_disco no Tártaro"]["valor"] == "1"
