"""19/12/2026 (Tártaro, família ssd_disco): SSD cheio é condição do Mac, não falha do Gateway.

O Prometeu chama o Cérbero em background a cada ronda; com o SSD cheio cada chamada virava um erro
`instalar_arma_sem_ssd` NOVO no Tártaro (10 ocorrências em 2 dias, 12 modelos diferentes). Agora a
caminho real (sem hestia_fn/pull_fn) entra em cooldown de 30 min e não registra erro no Tártaro.
"""
import time

from gateway import cerbero, hestia, tartaro


def _erros_ssd():
    return tartaro.listar_erros(categoria="ssd_disco")


def test_ssd_cheio_em_background_nao_vira_erro_no_tartaro(monkeypatch):
    cerbero._COOLDOWN_PULL_FALHA.clear()
    monkeypatch.setattr(cerbero, "_estimar_tamanho_gb_arma", lambda mod: 1.0)
    monkeypatch.setattr(
        hestia, "garantir_espaco_para_arma",
        lambda mod, tam, **kw: {"ok": False, "detalhe": "🏺 Héstia: SSD em 3.0 GB (< 15.0 GB exigidos)"},
    )

    # 1ª chamada (a real, em background): bloqueia sem espaço, entra em cooldown, NUNCA registra erro
    r1 = cerbero.preparar_e_instalar_arma("qwen2.5-coder:1.5b", instalados_override=[], sincrono=False)
    assert r1["ok"] is False and r1["status"] == "sem_espaco_ssd"
    assert "qwen2.5-coder:1.5b" in cerbero._COOLDOWN_PULL_FALHA
    assert _erros_ssd() == []

    # rondas seguintes do Prometeu: caem no cooldown, sem tocar Héstia e sem erro novo
    def nunca(**_):
        raise AssertionError("Héstia não deveria ser chamada em cooldown")
    monkeypatch.setattr(hestia, "garantir_espaco_para_arma", nunca)
    for _ in range(5):
        r = cerbero.preparar_e_instalar_arma("qwen2.5-coder:1.5b", instalados_override=[], sincrono=False)
        assert r["ok"] is False and r["status"] == "cooldown_ssd"
    assert _erros_ssd() == []

    # depois do cooldown (30 min) tenta de novo: mais um bloqueio, continua sem erro no Tártaro
    cerbero._COOLDOWN_PULL_FALHA["qwen2.5-coder:1.5b"] = time.time() - cerbero._COOLDOWN_PULL_S - 1
    monkeypatch.setattr(
        hestia, "garantir_espaco_para_arma",
        lambda mod, tam, **kw: {"ok": False, "detalhe": "🏺 Héstia: SSD em 3.0 GB (< 15.0 GB exigidos)"},
    )
    r2 = cerbero.preparar_e_instalar_arma("qwen2.5-coder:1.5b", instalados_override=[], sincrono=False)
    assert r2["ok"] is False and r2["status"] == "sem_espaco_ssd"
    assert _erros_ssd() == []
    cerbero._COOLDOWN_PULL_FALHA.clear()


def test_caminho_real_sincrono_ainda_registra_o_bloqueio(monkeypatch):
    """Pedido explícito (síncrono, caminho real sem fn injetada) continua registrando o bloqueio."""
    cerbero._COOLDOWN_PULL_FALHA.clear()
    monkeypatch.setattr(cerbero, "_estimar_tamanho_gb_arma", lambda mod: 1.0)
    monkeypatch.setattr(
        hestia, "garantir_espaco_para_arma",
        lambda mod, tam, **kw: {"ok": False, "detalhe": "🏺 Héstia: SSD em 3.0 GB (< 15.0 GB exigidos)"},
    )
    r = cerbero.preparar_e_instalar_arma("qwen2.5-coder:1.5b", instalados_override=[], sincrono=True)
    assert r["ok"] is False and r["status"] == "sem_espaco_ssd"
    from gateway import audit, db
    linhas = db.query("SELECT tipo, alvo, status FROM cerbero_acoes")
    assert any(x["tipo"] == "instalar_arma_sem_ssd" and x["alvo"] == "qwen2.5-coder:1.5b"
               and x["status"] == "erro" for x in linhas), linhas
    ev = [e for e in audit.list_events(module="cerbero") if e["action"] == "instalar_arma_sem_ssd"]
    assert len(ev) == 1 and ev[0]["target"] == "qwen2.5-coder:1.5b"
    cerbero._COOLDOWN_PULL_FALHA.clear()


def test_hestia_espaco_para_arma_bloqueio_ssd_nao_vira_erro_tartaro(monkeypatch, tmp_path):
    """Héstia bloquear pull por SSD cheio (via Cérbero/Prometeu/Sócrates) é proteção, não erro no Tártaro."""
    from gateway import ai_queue, db, disco

    cerbero._COOLDOWN_PULL_FALHA.clear()
    monkeypatch.setenv("GATEWAY_DISK_JANITOR", "1")
    monkeypatch.setattr(cerbero, "_estimar_tamanho_gb_arma", lambda mod: 1.5)
    monkeypatch.setattr(hestia, "espaco_modelos_ollama", lambda *a, **kw: {"externo": False, "montado": True})
    monkeypatch.setattr(disco, "HOME", tmp_path / "home")
    monkeypatch.setattr(disco, "OLLAMA", tmp_path / "ollama")
    (tmp_path / "ollama" / "manifests").mkdir(parents=True)
    (tmp_path / "ollama" / "blobs").mkdir(parents=True)
    monkeypatch.setattr(disco, "drive_raiz", lambda: None)
    monkeypatch.setattr(disco, "_caches", lambda: 0)
    monkeypatch.setattr(disco, "livre_gb", lambda: 14.0)
    q = ai_queue.AIQueue(start_worker=False)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: q)

    r = cerbero.preparar_e_instalar_arma("qwen2.5-coder:1.5b", instalados_override=[], sincrono=False)
    assert r["ok"] is False and r["status"] == "sem_espaco_ssd"
    assert tartaro.listar_erros() == []

    acoes_h = db.query("SELECT status, tipo, alvo FROM panteao_acoes WHERE agente='hestia' AND tipo='espaco_para_arma'")
    assert len(acoes_h) == 1
    assert acoes_h[0]["status"] == "tratado"

    monkeypatch.setattr(disco, "_caches", lambda: 1024 * 1024)
    monkeypatch.setattr(disco, "livre_gb", lambda: 14.8)
    r_parc = cerbero.preparar_e_instalar_arma("qwen2.5-coder:3b", instalados_override=[], sincrono=False)
    assert r_parc["ok"] is False and r_parc["status"] == "sem_espaco_ssd"
    assert tartaro.listar_erros() == []

    tartaro.sincronizar_historico()
    assert tartaro.listar_erros() == []

    cat, _, _ = tartaro.classificar_erro(
        "Pedido do Cérbero: precisa 15.0 GB (tinha 14.0 GB, ganhou 0.00 GB → 14.0 GB)",
        "panteao",
        "espaco_para_arma:qwen2.5-coder:1.5b",
    )
    assert cat == "ssd_disco"
    cerbero._COOLDOWN_PULL_FALHA.clear()