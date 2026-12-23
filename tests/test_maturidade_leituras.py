"""Medidores que liam errado: manual sem conteúdo, nota da arquitetura sem cache, contagem antes da hora."""
from gateway import maturidade_agentes, tartaro_metricas
from gateway.maturidade_agentes import base


def _ok(res, *nomes):
    return {m["nome"]: m["ok"] for m in res["metricas"] if m["nome"] in nomes}


def test_manual_do_agente_chega_com_conteudo():
    nome = "Tamanho robusto do manual `odisseu.md` (>= 600 chars)"
    r = maturidade_agentes.calcular_maturidade_agente("odisseu", forcar=True, persistir=False)
    assert _ok(r, nome) == {nome: True}


def test_nota_da_arquitetura_sem_cache_e_calculada(monkeypatch):
    from gateway import arquimedes

    monkeypatch.setattr(arquimedes, "mapa_arquitetura", lambda *a, **k: {"score_arquitetura_pct": 91.0})
    assert base.coletar_contexto_global()["arq_s"]["score_arquitetura_pct"] == 91.0


def test_tartaro_conta_depois_de_montar_e_usa_os_nomes_atuais():
    nomes = (
        "Matriz de armas do Prometeu acessível",
        "Sócrates vigia KPIs do ecossistema",
        "Contagem exata de métricas construídas até aqui (>=690)",
        "Sem exceção no motor de métricas do Tártaro",
        "Sistema 🌋 Tártaro + 700 Métricas + Enxoval operacional",
    )
    r = tartaro_metricas.calcular_metricas_tartaro(forcar=True, persistir=False)
    assert _ok(r, *nomes) == {n: True for n in nomes}
    assert r["total_metricas"] == 700
