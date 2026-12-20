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