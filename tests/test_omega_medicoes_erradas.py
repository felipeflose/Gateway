"""Duas métricas reprovavam sistema certo (29/12/2026): liam o texto do código procurando a coisa errada."""
from gateway import hercules_metricas, maturidade_agentes


def _por_codigo(res):
    return {m["nome"]: m for m in res["metricas"]}


def test_acessos_negados_contam_como_auditados_quando_a_auditoria_resume_a_janela():
    m = _por_codigo(maturidade_agentes.calcular_maturidade_agente("egide", forcar=True, persistir=False))
    assert m["Tentativas 401/403 registradas na Nêmesis (24h)"]["ok"]


def test_dossie_do_hercules_leva_15_grupos_de_erro_e_8_queixas():
    r = hercules_metricas.calcular_maturidade_hercules(forcar=True, persistir=False, incluir_metricas=True)
    assert _por_codigo(r)["Dossiê do Hércules reúne até 15 erros + 8 queixas Sócrates"]["ok"]
