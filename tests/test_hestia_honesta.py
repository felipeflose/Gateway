"""22/12/2026: a Héstia dizia "autocura" em 165 de 185 limpezas que liberaram quase nada, nunca enxergou um backup
(procurava module='backup', que ninguém grava) e registrou 387 vezes a mesma delegação do PostgreSQL."""
import os
import time

from gateway import audit, db, disco, hestia


def _saude(**k):
    return {"ssd_livre_gb": 50.0, "ssd_total_gb": 228.0, "ssd_uso_pct": 60.0, "pg_total_mb": 200.0,
            "bancos": [], "ultimo_backup": None, **k}


def _slo_backup(ult):
    return next(s for s in hestia.slos_agente(_saude(ultimo_backup=ult))["slos"] if s["id"] == "backup_idade_h")


def test_enxerga_o_backup_que_o_gateway_grava():
    audit.record("core", "backup_postgres", direction="admin", status="error", kind="6 bancos", error="falador_db")
    ub = hestia.coletar_saude()["ultimo_backup"]
    assert ub["status"] == "error" and ub["error"] == "falador_db"
    r = hestia.rodar_ciclo(saude_override=_saude(ultimo_backup=ub))
    assert [a["tipo"] for a in r["acoes"]] == ["backup_falho"]


def test_backup_so_conta_se_deu_certo_e_e_recente():
    agora = time.time()
    assert _slo_backup({"ts": agora - 3600, "status": "ok"})["ok"] is True
    assert _slo_backup({"ts": agora - 3600, "status": "error"})["ok"] is False
    assert _slo_backup({"ts": agora - 40 * 3600, "status": "ok"})["ok"] is False
    assert _slo_backup(None)["ok"] is False                    # sem registro não é "em dia"


def test_limpeza_que_nao_libera_nada_nao_e_autocura():
    r = hestia.rodar_ciclo(saude_override=_saude(ssd_livre_gb=17.0), limpar_fn=lambda: 0.01)
    assert [(a["tipo"], a["status"]) for a in r["acoes"]] == [("limpeza_ssd", "sem_efeito")]
    r = hestia.rodar_ciclo(saude_override=_saude(ssd_livre_gb=17.0), limpar_fn=lambda: 1.0)
    assert r["acoes"][0]["status"] == "autocura"
    r = hestia.rodar_ciclo(saude_override=_saude(ssd_livre_gb=19.9), limpar_fn=lambda: 0.2)
    assert r["acoes"][0]["status"] == "autocura"               # pouco, mas voltou à meta


def test_mesma_delegacao_aberta_registra_uma_vez_por_dia():
    s = _saude(pg_total_mb=6000.0, ssd_livre_gb=10.0)
    assert len(hestia.rodar_ciclo(saude_override=s, limpar_fn=lambda: 0.0)["acoes"]) == 2
    assert hestia.rodar_ciclo(saude_override=s, limpar_fn=lambda: 0.0)["acoes"] == []
    db.execute("UPDATE panteao_acoes SET criado_em = criado_em - 90000, acao_id = 'v' || acao_id")
    assert len(hestia.rodar_ciclo(saude_override=s, limpar_fn=lambda: 0.0)["acoes"]) == 2


def test_faxina_tira_so_resto_velho_do_pip_e_do_ollama(tmp_path, monkeypatch):
    tmp, fora = tmp_path / "T", tmp_path / "fora"
    fora.mkdir()
    (fora / "meu.txt").write_text("x")
    velho = time.time() - 2 * 86400
    for nome in ("pip-build-env-a", "pip-unpack-b", "ollama_update_verify1", "tmp.meu", "claude-501", "pip-unpack-novo"):
        (tmp / nome).mkdir(parents=True)
        (tmp / nome / "f").write_bytes(b"x" * 100)
        if nome != "pip-unpack-novo":
            os.utime(tmp / nome, (velho, velho))
    (tmp / "pip-build-env-link").symlink_to(fora)
    os.utime(tmp / "pip-build-env-link", (velho, velho), follow_symlinks=False)
    monkeypatch.setattr(disco, "TEMP", tmp)
    assert disco._restos_temporarios() == 300
    assert sorted(p.name for p in tmp.iterdir()) == ["claude-501", "pip-build-env-link", "pip-unpack-novo", "tmp.meu"]
    assert (fora / "meu.txt").exists()


def test_garantir_usa_os_restos_temporarios(monkeypatch):
    monkeypatch.setenv("GATEWAY_DISK_JANITOR", "1")
    livre = {"gb": 10.0}
    monkeypatch.setattr(disco, "livre_gb", lambda: livre["gb"])
    monkeypatch.setattr(disco, "_sobras_ollama", lambda q: 0)

    def restos():
        livre["gb"] = 26.0
        return 16 * 2**30
    monkeypatch.setattr(disco, "_restos_temporarios", restos)
    r = disco.garantir(25.0, None, pode_apagar_modelo=False)
    assert r["ok"] and r["feito"] == ["restos temporários: 16.0 GB"]
