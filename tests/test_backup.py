"""Backup diário dos bancos do PostgreSQL no Google Drive (02/12/2026). Roda pg_dump de verdade num banco de teste
quando há PostgreSQL local; senão, só as regras (escolha dos bancos, retenção, conferência)."""
import os
import shutil
import subprocess
from datetime import date, timedelta

import pytest

from gateway import backup


def test_escolhe_os_bancos_sem_os_de_teste(monkeypatch):
    monkeypatch.setattr(backup, "_listar_bancos", lambda: ["gateway_db", "gateway_test", "postgres", "falador_db",
                                                           "template1", "obsidian_graph_test"])
    assert backup.bancos() == ["falador_db", "gateway_db"]


def test_retencao_7_diarios_e_4_domingos(tmp_path):
    hoje = date(2026, 12, 2)
    for i in range(40):
        (tmp_path / (hoje - timedelta(days=i)).isoformat()).mkdir()
    (tmp_path / "nao-e-data").mkdir()
    apagados = backup.aplicar_retencao(tmp_path, hoje)
    ficaram = sorted(p.name for p in tmp_path.iterdir())
    assert "nao-e-data" in ficaram                       # o que não é pasta de backup nunca é apagado
    datas = [d for d in ficaram if d != "nao-e-data"]
    diarios = [(hoje - timedelta(days=i)).isoformat() for i in range(7)]
    extras = [d for d in datas if d not in diarios]
    assert set(diarios) <= set(datas)
    assert len(extras) == 4 and all(date.fromisoformat(d).weekday() == 6 for d in extras)
    assert len(apagados) == 40 - 7 - 4


def test_sem_drive_nao_faz_e_avisa(monkeypatch):
    monkeypatch.setattr(backup, "destino", lambda: None)
    avisos = []
    from gateway import whatsapp
    monkeypatch.setattr(whatsapp, "notify_admin", lambda t, **k: avisos.append(t) or True)
    r = backup.fazer()
    assert not r["ok"] and avisos


def _pg_ok():
    url = os.environ.get("GATEWAY_TEST_PG_URL") or "postgresql://felipeflose@localhost:5432/gateway_test"
    if not shutil.which(backup.PG_DUMP) and not os.path.exists(backup.PG_DUMP):
        return None
    try:
        subprocess.run([backup.PSQL, url, "-Atc", "select 1"], check=True, capture_output=True, timeout=5)
        return url
    except Exception:
        return None


def test_dump_de_verdade_e_conferido(tmp_path, monkeypatch):
    if not _pg_ok():
        pytest.skip("sem PostgreSQL local")
    monkeypatch.setattr(backup, "destino", lambda: tmp_path)
    monkeypatch.setattr(backup, "bancos", lambda: ["gateway_test"])
    r = backup.fazer()
    assert r["ok"], r
    arq = tmp_path / date.today().isoformat() / "gateway_test.dump"
    assert arq.exists() and arq.stat().st_size > 0
    assert r["bancos"]["gateway_test"]["conferido"] is True


def test_dump_quebrado_nao_conta_como_feito(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "destino", lambda: tmp_path)
    monkeypatch.setattr(backup, "bancos", lambda: ["x_db"])
    monkeypatch.setattr(backup, "_dump", lambda banco, arq: arq.write_bytes(b"lixo"))
    from gateway import whatsapp
    monkeypatch.setattr(whatsapp, "notify_admin", lambda t, **k: True)
    r = backup.fazer()
    assert not r["ok"] and r["bancos"]["x_db"]["conferido"] is False
