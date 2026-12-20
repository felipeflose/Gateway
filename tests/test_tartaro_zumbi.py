"""A autocura do Cérbero (tarefa zumbi >30 min na fila) é timeout de fila, não erro "desconhecido"."""
from gateway import tartaro


def test_tarefa_zumbi_do_cerbero_classifica_como_timeout():
    cat, sev, mot = tartaro.classificar_erro("Cérbero: tarefa zumbi (>30 min)", "ai_queue", "sdlc:programar")
    assert cat == "timeout" and sev == "media" and "30 min" in mot
    cat2 = tartaro.classificar_erro("Cérbero: tarefa interna expirada na fila (>30 min)", "ai_queue", "sdlc:programar")[0]
    assert cat2 == "timeout"


def test_demais_classificacoes_nao_mudaram():
    assert tartaro.classificar_erro("timed out waiting for llama-server", "ai_queue")[0] == "timeout"
    assert tartaro.classificar_erro("memória do Mac insuficiente para phi4:14b", "ai_queue")[0] == "ram_oom"
    assert tartaro.classificar_erro("algo nunca visto antes", "ai_queue")[0] == "desconhecido"