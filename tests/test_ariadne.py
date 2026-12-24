import json

from gateway import ariadne


def test_fio_mostra_fila_antes_do_historico(tmp_path, monkeypatch):
    (tmp_path / "fila").mkdir()
    (tmp_path / "fila" / "a.json").write_text(json.dumps({"ramo": "sdlc:claude/x", "quando": 5}))
    (tmp_path / "historico.jsonl").write_text(
        json.dumps({"ramo": "esteira/KAN-1", "status": "promovido", "quando": 1}) + "\nquebrado\n"
        + json.dumps({"ramo": "claude/y", "status": "revertido", "quando": 2, "motivo": "m"}) + "\n")
    monkeypatch.setattr(ariadne.jano, "_pasta", lambda: tmp_path)
    q = ariadne.quadro()
    assert [(p["quem"], p["estado"]) for p in q["pedidos"]] == [
        ("claude", "na fila"), ("claude", "revertido"), ("esteira", "promovido")]
    assert [a["nome"] for a in q["agentes"]] == ["Ariadne", "Angelia"]


def test_painel_desenha_ariadne_na_aba_do_jano():
    from pathlib import Path
    html = (Path(__file__).resolve().parents[1] / "gateway" / "panel.html").read_text(encoding="utf-8")
    assert "await quadroAriadne(v)" in html and "async function quadroAriadne" in html


def test_o_desenho_do_rio_recebe_o_fio_e_a_tabela_sai_do_topo(tmp_path, monkeypatch):
    (tmp_path / "fila").mkdir()
    (tmp_path / "fila" / "a.json").write_text('{"ramo": "claude/a", "quando": 2}')
    (tmp_path / "historico.jsonl").write_text('{"ramo": "claude/b", "status": "promovido", "quando": 1}\n')
    monkeypatch.setattr(ariadne.jano, "_pasta", lambda: tmp_path)
    assert ariadne.resumo() == {"fila": 1, "ultima": {"estado": "promovido", "quando": 1}}
    from pathlib import Path
    html = (Path(ariadne.__file__).parent / "panel.html").read_text(encoding="utf-8")
    assert '<details class="card" style="margin-bottom:12px"><summary>🧵' in html
