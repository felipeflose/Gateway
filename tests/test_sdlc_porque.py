import json

from gateway import db, sdlc_agora, sdlc_painel, sdlc_parte


def test_marcar_guarda_o_porque():
    a = sdlc_agora.marcar("demo", "KAN-1", "card", "coder", "m", 1, porque="primeiro da escada")
    assert a["porque"] == "primeiro da escada" and db.kv_get("sdlc_passos")[-1]["porque"] == "primeiro da escada"
    assert sdlc_agora.marcar("demo", "KAN-1", "card", "card")["porque"] == ""


def test_vivo_explica_cada_passo():
    vivo = sdlc_agora.vivo("demo", "KAN-1", "card", lambda m, p, t: "ok", "lider")
    vivo("a:3b", "p")
    passos = db.kv_get("sdlc_passos")
    assert passos[-2]["etapa"] == "coder" and passos[-2]["porque"] == "primeiro da escada"
    assert passos[-1]["etapa"] == "testes" and passos[-1]["porque"] == "a resposta chegou; os testes da spec decidem"
    vivo("a:3b", "p", temperatura=0.6)
    assert db.kv_get("sdlc_passos")[-2]["porque"] == "a volta anterior falhou; tenta de novo com outra temperatura"
    vivo("b:7b", "p")
    assert db.kv_get("sdlc_passos")[-2]["porque"] == "subiu de a:3b para b:7b: o anterior falhou"
    vivo("lider", "p")
    p = db.kv_get("sdlc_passos")[-1]
    assert p["etapa"] == "tech_lead" and p["porque"] == "os testes passaram; o tech lead confere com a spec"
