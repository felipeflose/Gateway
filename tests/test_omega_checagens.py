"""As checagens do Ω olham o que o código faz hoje, não um nome que já mudou."""
from gateway import db, hestia
from gateway.maturidade_agentes import infra


def test_hestia_audita_uma_vez_cada_decisao_de_espaco():
    volume = {"externo": True, "montado": False, "caminho": "/Volumes/X"}
    hestia.garantir_espaco_para_arma("m:7b", 4.0, livre_override=90.0)                                 # libera direto
    hestia.garantir_espaco_para_arma("g:70b", 40.0, volume_override=volume)                            # recusa direto
    hestia.garantir_espaco_para_arma("n:14b", 40.0, livre_override=1.0, limpar_fn=lambda precisa: 0.0)  # limpa e recusa
    linhas = db.query("SELECT target, status FROM audit_events WHERE action='espaco_para_arma' ORDER BY target")
    assert [r["target"] for r in linhas] == ["g:70b", "m:7b", "n:14b"]
    assert {r["target"]: r["status"] for r in linhas if r["target"] != "n:14b"} == {"g:70b": "denied", "m:7b": "ok"}


def test_parceiro_n2_vem_do_panteao_e_do_manual():
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    for ag in ("egide", "hermes", "mnemosine", "demeter"):
        assert infra._parceiro_no_manual(raiz, ag), ag
    assert infra._ESC_JS.search((raiz / "gateway/panel.html").read_text(encoding="utf-8"))
    assert not infra._ESC_JS.search("const descricao = 1")


def test_manual_informa_linhas_e_e_injetado():
    from pathlib import Path
    from gateway import playbooks
    assert playbooks.ler_playbook("cerbero")["linhas"] >= 15
    raiz = Path(__file__).resolve().parents[1]
    assert infra._injeta_manual(raiz) and infra._pais_nunca_apagados(raiz)


def test_regua_generica_reconhece_o_tradutor_de_sql_e_a_regra_do_n3():
    from gateway import omega
    ent = {"id": "novo", "nome": "Novo", "pilar": "autocura_governanca", "criticidade": 3.0, "categoria": "autonomo", "prefixo": "NOV", "tab": "omega", "fonte": "auto", "icone": "x"}
    _, metricas = omega._gerar_metricas_baseline(ent, prefixo="NOV", dim_prefix="NV", ctx={})
    for nome in ("Compatibilidade SQLite + PostgreSQL", "Queries SQL parametrizadas em banco"):
        assert [m["ok"] for m in metricas if m["nome"].startswith(nome)] == [True], nome
    n3 = [m["ok"] for m in metricas if "Oráculo N3" in m["nome"]]
    assert n3 == [True]


def test_orfao_reprova_slo_da_demeter_e_grupo_leva_ao_app():
    from pathlib import Path
    from gateway import demeter
    slos = demeter.slos_agente({"score_bancos_pct": 100.0, "orfaos_total": 3})["slos"]
    assert [x["id"] for x in slos if not x["ok"]] == ["colunas_sem_fk"]
    assert all(x["ok"] for x in demeter.slos_agente({"score_bancos_pct": 100.0, "orfaos_total": 0})["slos"])
    assert infra._roteia_grupo_para_app(Path(__file__).resolve().parents[1])


def test_orfao_reprova_slo_da_demeter_e_grupo_leva_ao_app():
    from pathlib import Path
    from gateway import demeter
    slos = demeter.slos_agente({"score_bancos_pct": 100.0, "orfaos_total": 3})["slos"]
    assert [x["id"] for x in slos if not x["ok"]] == ["colunas_sem_fk"]
    assert all(x["ok"] for x in demeter.slos_agente({"score_bancos_pct": 100.0, "orfaos_total": 0})["slos"])
    assert infra._roteia_grupo_para_app(Path(__file__).resolve().parents[1])
