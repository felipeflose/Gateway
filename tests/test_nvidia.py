"""Modelos da NVIDIA pelo opencode: travas, leitura do JSON e erros claros (sem chamar a NVIDIA de verdade)."""
import json
import types

import pytest

from gateway import nvidia


def _falso(monkeypatch, linhas, rc=0):
    vistos = {}
    def run(cmd, cwd=None, capture_output=True, text=True, timeout=None, env=None):
        vistos.update(cmd=cmd, cwd=cwd, env=env, cfg=json.loads(open(env["OPENCODE_CONFIG"]).read()))
        return types.SimpleNamespace(returncode=rc, stdout="\n".join(json.dumps(x) for x in linhas), stderr="")
    monkeypatch.setattr(nvidia.subprocess, "run", run)
    monkeypatch.setattr(nvidia, "disponivel", lambda: True)
    return vistos


def test_pedir_json_sem_ferramenta_nenhuma_e_sem_variaveis_da_anthropic(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    v = _falso(monkeypatch, [{"type": "step_start"}, {"type": "text", "part": {"text": 'Aqui: {"causa": "c", "regra": "r"}'}}])
    out = nvidia.pedir_json("por quê?", {"type": "object", "required": ["causa", "regra"]})
    assert out == {"causa": "c", "regra": "r"}
    assert v["cfg"]["permission"] == {"*": "deny"}, "os curadores não usam ferramenta nenhuma"
    assert nvidia.MODELO in v["cmd"] and "--standalone" in v["cmd"]
    assert not any(k.startswith("ANTHROPIC_") for k in v["env"])


@pytest.mark.parametrize("linhas,rc,trecho", [
    ([{"type": "text", "part": {"text": "não sei"}}], 0, "sem JSON"),
    ([{"type": "text", "part": {"text": '{"causa": "c"}'}}], 0, "sem os campos"),
    ([{"type": "error", "error": "rate limit"}], 1, "rate limit"),
    ([{"type": "step_finish"}], 0, "sem resposta"),
])
def test_erros_claros(monkeypatch, linhas, rc, trecho):
    _falso(monkeypatch, linhas, rc)
    with pytest.raises(nvidia.NvidiaErro, match=trecho):
        nvidia.pedir_json("x", {"type": "object", "required": ["causa", "regra"]})


def test_sem_opencode_avisa(monkeypatch):
    monkeypatch.setattr(nvidia, "disponivel", lambda: False)
    with pytest.raises(nvidia.NvidiaErro, match="não instalado"):
        nvidia.pedir_json("x", {})
