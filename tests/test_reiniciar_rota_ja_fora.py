import runpy
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "reiniciar_ocioso.py"


@pytest.mark.parametrize("antes,depois,rc", [(200, 200, 0), (503, 503, 0), (200, 503, 2), (503, 200, 0)])
def test_so_reprova_rota_que_parou_de_responder(antes, depois, rc):
    g = runpy.run_path(str(SCRIPT))["main"].__globals__
    reiniciado = []

    def get(url, **kw):
        om = url.endswith("/om/system/version")
        code = (depois if reiniciado else antes) if om else 200
        return SimpleNamespace(status_code=code, text="ok", json=lambda: {"ocioso": True, "motivos": []})

    g["requests"] = SimpleNamespace(get=get)
    g["subprocess"] = SimpleNamespace(run=lambda *a, **k: reiniciado.append(1))
    g["time"] = SimpleNamespace(time=lambda: 0.0, sleep=lambda s: None, strftime=lambda f: "")
    assert g["main"](10) == rc
