from pathlib import Path

from gateway import db, sdlc_painel, sdlc_parte


def test_culpa_de_cada_falha():
    partes = [
        {"parte": 1, "ok": False, "spec": "a"}, {"parte": 1, "ok": True, "spec": "a"},   # modelo errou
        {"parte": 2, "ok": False, "spec": "a"}, {"parte": 2, "ok": False, "spec": "a"},
        {"parte": 2, "ok": True, "spec": "b"},                                          # 2 do Claude
        {"parte": 3, "ok": False, "spec": "a"},                                         # em aberto
    ]
    assert sdlc_painel._culpa(partes, "parte") == (1, 2, 1)


def test_metricas_tem_as_falhas():
    ex = [{"key": "K1", "status": "falhou"}, {"key": "K1", "status": "aplicado"}, {"key": "K2", "status": "falhou"}]
    m = sdlc_painel._metricas(ex, [{"parte": 5, "ok": False, "spec": "x", "modelo": "m"},
                                   {"parte": 5, "ok": True, "spec": "y", "modelo": "m"}])
    assert (m["falhas_modelo"], m["falhas_claude"], m["falhas_abertas"]) == (1, 1, 1)


def test_registrar_guarda_a_impressao_da_spec():
    a = sdlc_parte.registrar(7, {"ok": False}, 1, "## Parte 7 — x")
    b = sdlc_parte.registrar(7, {"ok": True}, 1, "## Parte 7 — x (corrigida)")
    assert a["spec"] and b["spec"] and a["spec"] != b["spec"] and len(a["spec"]) == 12
    assert db.kv_get("sdlc_partes")[-1]["spec"] == b["spec"]


def test_principal_passa_o_texto_da_parte(tmp_path, monkeypatch):
    spec = tmp_path / "s.md"
    spec.write_text("# S\n\n## Parte 1 — um\ntexto um\n\n---\n\n## Parte 2 — dois\n")
    vistos = []
    monkeypatch.setattr(sdlc_parte, "registrar", lambda n, r, s, texto="": vistos.append(texto))
    sdlc_parte.principal([str(spec), "1", str(tmp_path), "--modelos", "m", "--testes", "t", "--arquivos", "a"],
                         rodar=lambda *a, **k: {"ok": True})
    assert vistos == ["## Parte 1 — um\ntexto um\n"]


def test_painel_mostra_as_falhas():
    t = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text()
    assert "Falhas: modelo · Claude" in t and "m.falhas_modelo" in t and "m.falhas_claude" in t
