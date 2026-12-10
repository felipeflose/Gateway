from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "gateway/static/esteira.html").read_text()


def test_tela_le_o_estado_sem_login_e_tem_as_colunas():
    assert 'fetch("/v1/sdlc")' in T and "data.execucoes" in T and "data.tarefas" in T
    for col in ("queued", "running", "completed", "failed", "Fila", "Rodando", "Feito", "Falhou"):
        assert col in T
    assert "function esc(" in T and T.count("setInterval(fetchStatus, 5000);") == 1
