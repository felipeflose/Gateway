import json

from gateway import db, sdlc_agora, sdlc_painel, sdlc_parte


def test_principal_explica_o_fim(tmp_path, monkeypatch):
    spec = tmp_path / "s.md"
    spec.write_text("# S\n\n## Parte 1 — um\ntexto\n")
    monkeypatch.setattr(sdlc_parte, "registrar", lambda *a, **k: {})
    args = [str(spec), "1", str(tmp_path), "--modelos", "m", "--testes", "t", "--arquivos", "a"]
    sdlc_parte.principal(args, rodar=lambda *a, **k: {"ok": True, "modelo": "m", "volta": 1})
    assert db.kv_get("sdlc_agora")["porque"] == "passou nos testes da spec"
    sdlc_parte.principal(args, rodar=lambda *a, **k: {"ok": False, "modelo": "m", "volta": 2})
    assert db.kv_get("sdlc_agora")["porque"] == "falhou em todas as voltas; o log está no resultado"


def test_registrar_diz_se_o_codigo_veio_copiado_da_spec():
    M = "=" * 3
    copiada = f"## Parte 9 — x\nA resposta é:\n```\n{M} EDITAR a.py {M}\n<<<<\nx\n====\ny\n>>>>\n{M} fim {M}\n```\n"
    assert sdlc_parte.registrar(9, {"ok": True}, 10, copiada)["copiado"] is True
    assert sdlc_parte.registrar(9, {"ok": True}, 10, f"## Parte 9 — x\n{M} a.py {M}\nX\n{M} fim {M}\n")["copiado"] is True
    assert sdlc_parte.registrar(9, {"ok": True}, 10, "## Parte 9 — x\nFaça a função soma.\n")["copiado"] is False
    assert sdlc_parte.registrar(9, {"ok": True}, 10)["copiado"] is False
