import inspect
from gateway import sdlc_agente


def test_worker_passa_pela_caixa_antes_da_rodada():
    src = inspect.getsource(sdlc_agente.start_worker)
    assert "sdlc_caixa.passar(j)" in src
    assert src.index("j = _jira()") < src.index("sdlc_caixa.passar(j)") < src.index("r = _rodada(j)")
    assert sdlc_agente.sdlc_caixa.passar
