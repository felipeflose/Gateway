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
