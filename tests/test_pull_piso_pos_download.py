"""21/12/2026 (Tártaro, família ssd_disco de ai_queue): o piso MIN_FREE_DISK_GB é o que sobra DEPOIS do download.
garantir_download já mira modelo + RESERVA_GB + 0.5; com ok=True o espaço é suficiente. Exigir piso extra travava
modelos pequenos: 'nomic-embed-text:latest' (272 MB) falhou com 14.6 GB livres e virou erro crítica no Tártaro."""
import httpx

from gateway import ai_queue, disco, hestia
from tests.conftest import manifest
from tests.test_ai_queue import FakeOllama, make_queue


def test_pull_com_faxina_ok_baixa_mesmo_abaixo_do_piso(monkeypatch):
    monkeypatch.setattr(disco, "garantir_download", lambda *a, **k: {"ok": True, "livre_gb": 14.6, "feito": []})
    monkeypatch.setattr(ai_queue, "_versao_cache", {})
    monkeypatch.setattr(ai_queue.shutil, "disk_usage", lambda p: type("U", (), {"free": int(14.6 * 1024 ** 3)})())
    monkeypatch.setattr(hestia, "espaco_modelos_ollama", lambda: {"externo": False})

    class Pull(FakeOllama):
        def __call__(self, req):
            if req.url.path == "/api/version":
                return httpx.Response(200, json={"version": "0.21.2"})
            if req.url.path == "/api/pull":
                return httpx.Response(200, content=(b'{"status": "success"}\n'))
            return super().__call__(req)

    q = make_queue(Pull(), start=False)
    ok, why = q.pull("nomic-embed-text:latest")
    assert ok is True and why == ""


def test_faxina_sem_ok_continua_recusando_e_entrando_em_cooldown(monkeypatch):
    monkeypatch.setattr(disco, "garantir_download", lambda *a, **k: {"ok": False, "livre_gb": 14.6, "feito": []})
    monkeypatch.setattr(ai_queue, "_versao_cache", {})
    monkeypatch.setattr(ai_queue.shutil, "disk_usage", lambda p: type("U", (), {"free": int(14.6 * 1024 ** 3)})())
    monkeypatch.setattr(hestia, "espaco_modelos_ollama", lambda: {"externo": False})

    q = make_queue(FakeOllama(), start=False)
    ok, why = q.pull("nomic-embed-text:latest")
    assert ok is False and "faxina do SSD não conseguiu liberar espaço" in why
    ok2, why2 = q.pull("nomic-embed-text:latest")
    assert ok2 is False and "cooldown" in why2