"""Reinício ocioso das apps (02/12/2026): o Gateway pausa a app, espera ela ficar ociosa, reinicia pelo launchd,
confere a saúde e tira a pausa. Antes isso era feito na mão (pausar a esteira do Falador, esperar, kickstart)."""
import httpx
import pytest

from gateway import procs, registry, reinicio
from gateway.registry import ManifestError
from tests.conftest import manifest

R = {"label": "com.demo.app", "ocioso": {"url": "http://127.0.0.1:8051/status", "campo": "busy", "valor": False},
     "pausar": "http://127.0.0.1:8051/pause", "retomar": "http://127.0.0.1:8051/resume",
     "saude": "http://127.0.0.1:8051/status", "prazo_min": 1}


def _registrar(**r):
    m = manifest(processes=[{"label": "com.demo.app"}], reinicio={**R, **r})
    registry.register(m)


class App:
    def __init__(self, ocupado_por=2):
        self.chamadas = []
        self.ocupado_por = ocupado_por
        self.no_ar = True

    def __call__(self, method, url, **kw):
        self.chamadas.append((method, url.rsplit("/", 1)[-1]))
        if not self.no_ar:
            raise httpx.ConnectError("caiu")
        if url.endswith("/status"):
            self.ocupado_por -= 1
            return httpx.Response(200, json={"busy": self.ocupado_por > 0})
        return httpx.Response(200, json={"ok": True})


@pytest.fixture
def app(monkeypatch):
    a = App()
    monkeypatch.setattr(reinicio, "_req", a)
    monkeypatch.setattr(reinicio, "ESPERA_S", 0)
    reinicios = []
    monkeypatch.setattr(procs, "job_restart", lambda label: reinicios.append(label) or {"ok": True})
    a.reinicios = reinicios
    return a


def test_pausa_espera_ociosa_reinicia_confere_e_retoma(app):
    _registrar()
    r = reinicio.reiniciar("demo", esperar=True)
    assert r["estado"] == "ok", r
    assert app.reinicios == ["com.demo.app"]
    nomes = [n for _, n in app.chamadas]
    assert nomes[0] == "pause" and nomes[-2:] == ["resume", "status"]      # retoma e confere que saiu da pausa
    assert nomes.index("pause") < nomes.index("status") and "resume" not in nomes[:-2]
    assert reinicio.estado("demo")["estado"] == "ok"


def test_nao_fica_ociosa_no_prazo_nao_reinicia_e_retoma(app, monkeypatch):
    _registrar()
    app.ocupado_por = 10 ** 9
    monkeypatch.setattr(reinicio, "_prazo_s", lambda cfg: 0)
    avisos = []
    from gateway import whatsapp
    monkeypatch.setattr(whatsapp, "notify_admin", lambda t, **k: avisos.append(t) or True)
    r = reinicio.reiniciar("demo", esperar=True)
    assert r["estado"] == "erro" and "ociosa" in r["erro"]
    assert app.reinicios == [] and [n for _, n in app.chamadas][-2:] == ["resume", "status"] and avisos


def test_manifesto_so_aceita_localhost_e_label_da_propria_app():
    with pytest.raises(ManifestError):
        _registrar(pausar="http://exemplo.com/pause")
    with pytest.raises(ManifestError):
        _registrar(label="com.outra.app")
    with pytest.raises(ManifestError):
        _registrar(ocioso={"url": "http://127.0.0.1:1/s"})          # falta campo


def test_app_sem_reinicio_declarado():
    registry.register(manifest())
    assert reinicio.reiniciar("demo", esperar=True)["estado"] == "erro"


def test_gateway_caiu_no_meio_quem_liga_retoma(app, monkeypatch):
    """Falador, 03/12/2026: o Gateway reiniciou no meio, o finally nunca rodou e a esteira ficou 20 h pausada."""
    _registrar()
    reinicio._gravar("demo", estado="reiniciando", pausou=True)
    assert reinicio.retomar_pendentes() == ["demo"]
    assert "resume" in [n for _, n in app.chamadas]
    e = reinicio.estado("demo")
    assert e["pausou"] is False and e["estado"] == "erro"
    assert reinicio.retomar_pendentes() == []                            # já retomada: não repete


def test_retomar_que_nao_pega_tenta_de_novo_e_avisa(app, monkeypatch):
    from gateway import whatsapp
    _registrar()
    avisos = []
    monkeypatch.setattr(whatsapp, "notify_admin", lambda t, **k: avisos.append(t) or True)
    monkeypatch.setattr(reinicio, "_req", lambda m, u, **k: httpx.Response(200, json={"paused": True, "busy": False}))
    reinicio._gravar("demo", pausou=True)
    assert reinicio._retomar("demo", R) is False
    assert avisos and reinicio.estado("demo")["pausou"] is True          # continua pendente para a próxima volta
