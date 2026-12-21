"""Errno 54 (Connection reset by peer) do Jira não pode derrubar o ciclo do Odisseu.

A família `rede_http` do Tártaro vinha de `ciclo_erro` do Odisseu: uma queda transitória
de socket no Jira (`<urlopen error [Errno 54] Connection reset by peer>`) subia pela
`rodar_ciclo` inteira porque o cliente Jira não repetia a chamada. Com o retry em
`sdlc_agente._urlopen`, uma queda isolada é absorvida e o ciclo segue.
"""
import urllib.error
import urllib.request

from gateway import sdlc_agente


def _urlerror():
    return urllib.error.URLError(ConnectionResetError(54, "Connection reset by peer"))


def test_urlopen_repete_em_queda_transitoria_e_passa(monkeypatch):
    chamadas = {"n": 0}

    def fake_urlopen(req, timeout=None):
        chamadas["n"] += 1
        if chamadas["n"] < 3:
            raise _urlerror()
        return "ok"

    monkeypatch.setattr(sdlc_agente.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(sdlc_agente.time, "sleep", lambda s: None)

    r = sdlc_agente._urlopen(urllib.request.Request("http://x"), timeout=1)
    assert r == "ok"
    assert chamadas["n"] == 3


def test_urlopen_desiste_apos_tentativas(monkeypatch):
    chamadas = {"n": 0}

    def fake_urlopen(req, timeout=None):
        chamadas["n"] += 1
        raise _urlerror()

    monkeypatch.setattr(sdlc_agente.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(sdlc_agente.time, "sleep", lambda s: None)

    try:
        sdlc_agente._urlopen(urllib.request.Request("http://x"), timeout=1)
        assert False, "deveria relançar o erro após esgotar as tentativas"
    except urllib.error.URLError:
        pass
    assert chamadas["n"] == 3


def test_urlopen_nao_repete_erro_http(monkeypatch):
    chamadas = {"n": 0}

    def fake_urlopen(req, timeout=None):
        chamadas["n"] += 1
        raise urllib.error.HTTPError("http://x", 401, "Unauthorized", {}, None)

    monkeypatch.setattr(sdlc_agente.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(sdlc_agente.time, "sleep", lambda s: None)

    try:
        sdlc_agente._urlopen(urllib.request.Request("http://x"), timeout=1)
        assert False, "deveria relançar HTTPError na hora"
    except urllib.error.HTTPError:
        pass
    assert chamadas["n"] == 1


def test_buscar_jira_sobrevive_a_uma_queda_de_socket(monkeypatch):
    """Sem o retry, o Errno 54 subia pela `rodar_ciclo` e virava `ciclo_erro` no Tártaro."""
    chamadas = {"n": 0}

    def fake_urlopen(req, timeout=None):
        chamadas["n"] += 1
        if chamadas["n"] == 1:
            raise _urlerror()

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b'{"issues": []}'

        return Resp()

    monkeypatch.setattr(sdlc_agente.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(sdlc_agente.time, "sleep", lambda s: None)

    j = sdlc_agente.Jira()
    assert j.buscar("project = KAN") == []
    assert chamadas["n"] == 2