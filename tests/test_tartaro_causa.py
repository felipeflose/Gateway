"""O tipo do erro no Tártaro sai do erro, não do palpite de causa escrito pela IA."""
from gateway import tartaro


def test_causa_escrita_pela_ia_nao_muda_o_tipo_do_erro():
    tipo = lambda txt, org="atlas": tartaro.classificar_erro(txt, org)[0]
    assert tipo("KAN-1880 (falhou): 45 deselected in 0.25s | causa=O código retorna um estado de memória inconsistente") == "codigo_teste"
    assert tipo("KAN-96 (falhou): ERRORS ERROR collecting tests/test_analise.py import json") == "codigo_teste"
    # os de verdade continuam onde estavam
    assert tipo("memória do Mac insuficiente para phi4:14b (livre 3.7 GB, precisa ~10.6 GB)", "ai_queue") == "ram_oom"
    assert tipo("erro: Command '['git', '-C', '/x', 'commit']' returned non-zero exit status 1. | causa=-") == "git_worktree"
    assert tipo("resposta vazia do modelo, JSON inválido", "ai_queue") == "json_invalido"


def test_erro_resolvido_que_volta_reabre():
    from gateway import db
    r = tartaro.registrar_erro(origem="core", erro_bruto="disk_cleanup: 24.4 → 24.4 GB livres (alvo 25)", agente="hestia",
                               capturar_infra=False)
    tartaro.resolver_erro(r["erro_id"], "consertado")
    assert db.one("SELECT status FROM tartaro_erros WHERE erro_id=?", (r["erro_id"],))["status"] == "resolvido"
    tartaro.registrar_erro(origem="core", erro_bruto="disk_cleanup: 24.4 → 24.4 GB livres (alvo 25)", agente="hestia",
                           capturar_infra=False)
    linha = db.one("SELECT status, resolvido_em, ocorrencias FROM tartaro_erros WHERE erro_id=?", (r["erro_id"],))
    assert linha["status"] == "aberto" and linha["resolvido_em"] is None and linha["ocorrencias"] == 2
