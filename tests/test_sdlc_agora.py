from gateway import db, sdlc_agente, sdlc_agora, sdlc_painel, sdlc_parte


def test_vivo_marca_coder_testes_e_tech_lead():
    vistos = []
    pedir = lambda m, p, t: vistos.append(db.kv_get("sdlc_agora")["etapa"]) or "ok"
    f = sdlc_agora.vivo("falador", "KAN-9", "card", pedir, "lider")
    f("qwen2.5-coder:7b", "p", temperatura=0.2)
    assert db.kv_get("sdlc_agora")["etapa"] == "testes"
    f("lider", "p", 0.2)
    f("qwen2.5-coder:7b", "p", 0.6)
    a = db.kv_get("sdlc_agora")
    assert vistos == ["coder", "tech_lead", "coder"]
    assert a["app"] == "falador" and a["alvo"] == "KAN-9" and a["modelo"] == "qwen2.5-coder:7b" and a["volta"] == 2
    assert [p["etapa"] for p in db.kv_get("sdlc_passos")] == ["coder", "testes", "tech_lead", "coder", "testes"]


def test_lider_como_primeiro_coder_conta_como_coder():
    f = sdlc_agora.vivo("gateway", "Parte 1", "s.md", lambda m, p, t: "ok", "lider")
    f("lider", "p", 0.2)
    assert db.kv_get("sdlc_agora")["etapa"] == "testes"


def test_passos_guardam_so_30():
    for i in range(40):
        sdlc_agora.marcar("a", f"K{i}", "s", "card")
    p = db.kv_get("sdlc_passos")
    assert len(p) == 30 and p[-1]["alvo"] == "K39"


def test_principal_marca_card_e_pronto(tmp_path):
    spec = tmp_path / "s.md"; spec.write_text("x")
    argv = [str(spec), "31", str(tmp_path), "--modelos", "m", "--testes", "t.py", "--arquivos", "a.py"]
    sdlc_parte.principal(argv, rodar=lambda *a, **k: {"ok": True, "modelo": "m", "volta": 1})
    etapas = [(p["alvo"], p["etapa"]) for p in db.kv_get("sdlc_passos")]
    assert etapas[-2:] == [("Parte 31", "card"), ("Parte 31", "pronto")]


def test_agente_marca_o_card(tmp_path, monkeypatch):
    (tmp_path / "s.md").write_text("x")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: {"status": "falhou", "voltas": 1, "diff": "", "motivo": "x"})

    class J:
        mover = comentar = tirar_label = lambda *a: None

    sdlc_agente._rodada(J(), cards=lambda: [{"key": "KAN-5", "app": "boa", "spec": "s.md"}])
    assert [(p["alvo"], p["etapa"]) for p in db.kv_get("sdlc_passos")][-2:] == [("KAN-5", "card"), ("KAN-5", "falhou")]


def test_estado_traz_agora_e_passos():
    sdlc_agora.marcar("a", "K", "s", "coder", "m", 1)
    e = sdlc_painel._estado()
    assert e["agora"]["etapa"] == "coder" and e["passos"][-1]["alvo"] == "K"
