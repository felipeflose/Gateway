from gateway import db, sdlc_painel, sdlc_parte


def test_registrar_guarda_a_parte_no_banco():
    sdlc_parte.registrar(24, {"ok": True, "modelo": "qwen2.5-coder:7b", "volta": 1, "auditoria": "OK"}, 61.4)
    sdlc_parte.registrar(25, {"ok": False, "modelo": "qwen2.5-coder:14b", "volta": 2, "erro": "x" * 999}, 300)
    p = db.kv_get("sdlc_partes")
    assert [x["parte"] for x in p] == [24, 25] and p[0]["segundos"] == 61 and p[0]["ok"] is True
    assert len(p[1]["erro"]) == 300 and p[1]["auditoria"] == ""


def test_principal_registra(tmp_path):
    spec = tmp_path / "s.md"; spec.write_text("x")
    argv = [str(spec), "7", str(tmp_path), "--modelos", "m", "--testes", "t.py", "--arquivos", "a.py"]
    sdlc_parte.principal(argv, rodar=lambda *a, **k: {"ok": True})
    assert db.kv_get("sdlc_partes")[-1]["parte"] == 7


def test_metricas():
    ex = [{"status": "aplicado", "voltas": 1, "motivo": "", "inicio": 0, "fim": 120},
          {"status": "aprovado", "voltas": 2, "motivo": "tech lead ajustou", "inicio": 0, "fim": 240},
          {"status": "falhou", "voltas": 3, "motivo": "x", "inicio": 0, "fim": 360},
          {"status": "rodando", "voltas": 0}]
    partes = [{"ok": True, "modelo": "a", "volta": 1}, {"ok": True, "modelo": "a", "volta": 2},
              {"ok": False, "modelo": "b", "volta": 2}, {"ok": True, "modelo": "b", "volta": 1}]
    m = sdlc_painel._metricas(ex, partes)
    assert m["cards"] == 3 and m["cards_aprovados_pct"] == 67 and m["cards_primeira_volta_pct"] == 33
    assert m["cards_tech_lead_ajustou"] == 1 and m["cards_minutos_medio"] == 4.0
    assert m["partes"] == 4 and m["partes_ok_pct"] == 75 and m["partes_primeira_volta_pct"] == 50
    assert m["partes_por_modelo"] == {"a": 2, "b": 1}
    assert sdlc_painel._metricas([], []) ["cards_aprovados_pct"] is None


def test_estado_traz_metricas():
    assert "metricas" in sdlc_painel._estado()
