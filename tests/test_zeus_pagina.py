"""Página do Zeus: medidas, tabuleiro pelos logs e perguntas sobre o código (24/12/2026)."""
from fastapi.testclient import TestClient

from gateway import audit, db, main, zeus_codigo, zeus_haiku, zeus_ordem, zeus_pagina

ADM = {"Authorization": "Bearer admin-test"}


def test_mede_pelo_menos_setenta_coisas_e_conta_as_decisoes():
    audit.record("zeus", "ordem", target="argos", kind="respostas", status="ok")
    audit.record("zeus", "ordem", target="argos", kind="haiku", status="negado")
    p = zeus_pagina.pagina()
    assert p["total_metricas"] >= 70
    auto = {i["nome"]: i["valor"] for i in p["metricas"][0]["itens"]}
    assert auto["Pedidos julgados"] == 2 and auto["Negados"] == 1 and auto["Pela skill"] == 1
    assert [d["aprova"] for d in p["decisoes"]] == [False, True]


def test_tabuleiro_segue_os_logs_e_marca_o_atrasado():
    passo = lambda alvo, etapa, quando: {"app": "gateway", "alvo": alvo, "etapa": etapa, "quando": quando}
    db.kv_set("sdlc_passos", [passo("KAN-1", "card", 100), passo("KAN-1", "coder", 110), passo("KAN-1", "testes", 130),
                              passo("KAN-2", "card", 100), passo("KAN-2", "falhou", 120)])
    t = zeus_pagina.tabuleiro(agora=5000)
    p = {x["id"]: x for x in t["pecas"]}
    assert p["KAN-1"]["casa"] == 3 and p["KAN-1"]["proxima"] == 4 and p["KAN-1"]["atrasada"]
    assert p["KAN-2"]["falhou"] and p["KAN-2"]["casa"] == 1 and p["KAN-2"]["proxima"] is None
    assert [l["para"] for l in t["lances"] if l["peca"] == "KAN-1"] == [1, 2, 3]


def test_sabe_onde_esta_cada_if():
    f = zeus_codigo.buscar("zeus_libera liberado ouvir ordem")
    assert any(x["arquivo"] == "gateway/zeus_libera.py" for x in f)
    ouvir = next(x for x in f if x["funcao"] == "ouvir")
    assert any("verbo" in i["se"] for i in ouvir["ifs"])
    assert zeus_codigo.resumo()["ifs"] > 500


def test_a_pergunta_em_portugues_acha_quem_decide():
    achadas = [f"{f['arquivo']}:{f['funcao']}" for f in zeus_codigo.buscar("quando o Zeus nega um pedido e avisa o Felipe?")]
    assert "gateway/zeus_ordem.py:perguntar" in achadas
    prazo = [f"{f['arquivo']}" for f in zeus_codigo.buscar("o zeus libera um agente por quanto tempo?")]
    assert "gateway/zeus_libera.py" in prazo


def test_responde_com_fonte_e_sem_modelo_diz_onde_esta():
    r = zeus_codigo.perguntar("como o liberado do zeus funciona?", pedir=lambda p, t: {"ok": True, "response": "assim"})
    assert r["ok"] and r["resposta"] == "assim" and r["fontes"] and "codigo" not in r["fontes"][0]
    r = zeus_codigo.perguntar("como o liberado do zeus funciona?", pedir=lambda p, t: {"ok": False, "error": "fora"})
    assert not r["ok"] and "gateway/" in r["resposta"]


def test_as_rotas_so_respondem_ao_admin():
    with TestClient(main.app) as c:
        assert c.get("/v1/zeus/pagina").status_code in (401, 403)
        assert c.get("/v1/zeus/pagina", headers=ADM).json()["tabuleiro"]["casas"][0] == "Spec"
        assert c.post("/v1/zeus/codigo", json={}, headers=ADM).status_code == 400


def test_cada_decisao_guarda_o_pedido_e_a_justificativa(monkeypatch, tmp_path):
    skill = tmp_path / "SKILL.md"
    skill.write_text("- socrates | julgar KPI * => SIM | julgue | código\n", encoding="utf-8")
    monkeypatch.setenv("ZEUS_RESPOSTAS", str(skill))
    monkeypatch.setattr(zeus_haiku, "LIGADOS", ("haiku",))
    monkeypatch.setitem(zeus_haiku.JUIZES, "haiku", lambda t, a: {"aprova": False, "porque": "espere a fila"})
    zeus_ordem.perguntar("socrates", "julgar KPI x")
    zeus_ordem.perguntar("argos", "outra coisa")
    db.kv_set("zeus_liberados", {"argos": 9e12})
    zeus_ordem.perguntar("argos", "outra coisa")
    d = zeus_pagina.pagina()["decisoes"]
    assert [x["quem"] for x in d] == ["liberação do Felipe", "haiku", "pela skill"]
    assert d[2]["pergunta"] == "julgar KPI x" and d[2]["porque"] == "julgue — regra: socrates | julgar KPI * (código)"
    assert d[1]["porque"] == "espere a fila" and not d[1]["aprova"]
