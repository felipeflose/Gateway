"""Bloco AO VIVO do Jano: endpoint /v1/admin/jano/agora e renderização no panel.html."""
import json
import time
from pathlib import Path

from gateway import config, controle


def test_jano_agora_ocioso_com_fila(tmp_path, monkeypatch):
    fila_dir = tmp_path / "jano" / "fila"
    fila_dir.mkdir(parents=True)
    (fila_dir / "a.json").write_text(json.dumps({"ramo": "agy/primeiro", "card": "", "quando": time.time() - 60}))
    (fila_dir / "b.json").write_text(json.dumps({"ramo": "agy/segundo", "card": "KAN-1", "quando": time.time() - 10}))
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)

    res = controle.jano_agora(proc_fn=lambda: None, trava_fn=lambda: False, ramo_qa_fn=lambda: "")
    assert res["trabalhando"] is False
    assert res["etapa"] == "ocioso"
    assert res["ramo_atual"] == ""
    assert [x["ramo"] for x in res["fila"]] == ["agy/primeiro", "agy/segundo"]
    assert "janela" in res


def test_jano_agora_detecta_etapas_em_andamento(tmp_path, monkeypatch):
    fila_dir = tmp_path / "jano" / "fila"
    fila_dir.mkdir(parents=True)
    (fila_dir / "a.json").write_text(json.dumps({"ramo": "agy/teste", "card": "", "quando": time.time() - 30}))
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)

    # 1. Baseline pytest antes do merge no QA
    r1 = controle.jano_agora(
        proc_fn=lambda: {"pid": 123, "tempo": "01:12", "filhos": ["python -m pytest -q tests"]},
        trava_fn=lambda: True,
        ramo_qa_fn=lambda: "",
    )
    assert r1["trabalhando"] is True
    assert r1["etapa"] == "baseline" and r1["etapa_idx"] == 1
    assert r1["ramo_atual"] == "agy/teste"

    # 2. Pytest após merge do ramo no QA
    r2 = controle.jano_agora(
        proc_fn=lambda: {"pid": 123, "tempo": "02:05", "filhos": ["python -m pytest -q tests"]},
        trava_fn=lambda: True,
        ramo_qa_fn=lambda: "agy/teste",
    )
    assert r2["etapa"] == "testes_qa" and r2["etapa_idx"] == 2
    assert r2["ramo_atual"] == "agy/teste"

    # 3. Fumaça QA
    r3 = controle.jano_agora(
        proc_fn=lambda: {"pid": 123, "tempo": "03:00", "filhos": ["pg_dump gateway_db"]},
        trava_fn=lambda: True,
        ramo_qa_fn=lambda: "agy/teste",
    )
    assert r3["etapa"] == "fumaca_qa" and r3["etapa_idx"] == 3

    # 4. Promovendo / reiniciando prod
    r4 = controle.jano_agora(
        proc_fn=lambda: {"pid": 123, "tempo": "03:30", "filhos": ["python scripts/reiniciar_ocioso.py"]},
        trava_fn=lambda: True,
        ramo_qa_fn=lambda: "agy/teste",
    )
    assert r4["etapa"] == "promovendo" and r4["etapa_idx"] == 4


def test_panel_html_tem_bloco_jano_ao_vivo():
    html = (Path(__file__).resolve().parent.parent / "gateway/panel.html").read_text(encoding="utf-8")
    assert "quadroJanoAoVivo" in html
    assert "/v1/admin/jano/agora" in html
    assert "Processo de subida do Jano" in html
