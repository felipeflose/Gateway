"""22/12/2026: a Héstia dizia "autocura" em 165 de 185 limpezas que liberaram quase nada, nunca enxergou um backup
(procurava module='backup', que ninguém grava) e registrou 387 vezes a mesma delegação do PostgreSQL."""
import os
import threading
import time

from gateway import ai_queue, arena_prometeu, audit, db, disco, hestia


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


class _Fila:
    def __init__(self, modelos, carregados=(), na_fila=()):
        self.modelos, self.carregados, self.na_fila, self.apagados = modelos, carregados, na_fila, []

    def installed_models(self):
        return [{"name": n, "size_gb": 9.0, "modified_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - h * 3600))}
                for n, h in self.modelos]

    def loaded_models(self):
        return [{"name": n} for n in self.carregados]

    def delete_model(self, nome, forcar=False):
        if nome in self.na_fila:
            return False, "em uso na fila"
        self.apagados.append(nome)
        return True, ""


def _prova(model, funcoes, horas=48, detalhes=None):
    db.garantir_modelo(model)
    for f in funcoes:
        db.execute("INSERT INTO prometeu_provas(model, funcao, nota_pct, detalhes, medido_em) VALUES(?,?,?,?,?)",
                   (model, f, 50.0, detalhes, time.time() - horas * 3600))


def test_modelo_sem_as_seis_provas_sai_do_ssd(monkeypatch):
    todas = list(arena_prometeu.FUNCOES)
    _prova("completo:7b", todas)
    db.execute("UPDATE prometeu_provas SET nota_pct=100 WHERE model='completo:7b'")
    _prova("quase:7b", todas)                                      # 6 provas feitas, mas sem 100% em tudo
    _prova("parcial:7b", todas[:3])                                # começou e não terminou: fazendo prova
    db.garantir_modelo("garimpo:3b")
    db.execute("INSERT INTO garimpo(model, status) VALUES('garimpo:3b', 'baixado')")
    _prova("velha:7b", todas, detalhes='[{"id": "bateria-antiga"}]')   # nota de bateria antiga não vale
    monkeypatch.setattr(arena_prometeu, "em_prova", lambda: {"agora:7b"})
    q = _Fila([(n, 72) for n in ("completo:7b", "parcial:7b", "garimpo:3b", "velha:7b", "quase:7b", "phi4:14b", "agora:7b",
                                "ocupado:7b", "carregado:7b", "nomic-embed-text:latest")] + [("novo:3b", 2)],
              carregados=["carregado:7b"], na_fila=["ocupado:7b"])
    acoes = hestia.tirar_sem_provas(q)
    assert q.apagados == ["velha:7b", "quase:7b", "phi4:14b", "novo:3b"]          # recém-baixado sem estar em prova também sai
    assert {a["tipo"] for a in acoes} == {"modelo_sem_provas"} and len(acoes) == 4
    q._baixando = {"model": "x"}
    assert hestia.tirar_sem_provas(q) == []                        # apagar durante download cancela o download


def test_nao_ha_modelo_base_so_a_tarefa_na_fila_protege():
    q = ai_queue.AIQueue.__new__(ai_queue.AIQueue)
    q._lock, q._active, q._heap = threading.RLock(), None, []
    q.pins = lambda: []
    assert q.is_protected("phi4:14b")[0] is False
    _prova("phi4:14b", list(arena_prometeu.FUNCOES))
    assert q.is_protected("phi4:14b")[0] is False
    q._active = type("T", (), {"task_id": "t", "status": "running", "model": "qwen2.5-coder:14b"})()
    assert q.is_protected("qwen2.5-coder:14b")[0] is True          # sem provas, mas rodando: a fila protege


def test_coletar_saude_exclui_copias_qa_dev_e_testes_do_pg_total_mb(monkeypatch):
    monkeypatch.delenv("GATEWAY_AMBIENTE", raising=False)
    linhas = [
        {"datname": "gateway_db", "sz": 1000 * 1024**2},
        {"datname": "gateway_qa_db", "sz": 2100 * 1024**2},
        {"datname": "gateway_dev_db", "sz": 50 * 1024**2},
        {"datname": "gateway_test", "sz": 25 * 1024**2},
        {"datname": "ensaio_gateway_db_120000", "sz": 300 * 1024**2},
        {"datname": "postgres", "sz": 10 * 1024**2},
        {"datname": "falador_db", "sz": 500 * 1024**2},
    ]
    orig_query = db.query
    monkeypatch.setattr(db, "query", lambda sql, *a, **k: linhas if "pg_database_size" in sql else orig_query(sql, *a, **k))
    s = hestia.coletar_saude()
    assert s["pg_total_mb"] == 1500.0
    assert [b["nome"] for b in s["bancos"]] == ["gateway_db", "falador_db"]
