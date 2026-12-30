"""Hércules, Asclépio e Odisseu: nuvem só depois que um local testado falhar (Felipe, 30/12/2026)."""
from types import SimpleNamespace

import pytest

from gateway import arena_prometeu, cura, forja_nvidia, hercules, nvidia, odisseu, prometeu


@pytest.fixture(autouse=True)
def ligado(monkeypatch):
    monkeypatch.setenv("GATEWAY_LOCAL_PRIMEIRO", "1")
    monkeypatch.setattr(forja_nvidia, "armas", lambda *a: ["nvidia/x"])
    monkeypatch.setattr(forja_nvidia, "relatar", lambda *a, **k: None)
    monkeypatch.setattr(nvidia, "disponivel", lambda: True)


def _asclepio(monkeypatch, local, local_falha):
    chamados = []

    def pedir(prompt, schema, *, timeout_s, modelo):
        chamados.append(modelo)
        if local_falha and not modelo.startswith("nvidia/"):
            raise nvidia.NvidiaErro("json ruim")
        return {"ok": 1}

    monkeypatch.setattr(nvidia, "pedir_json", pedir)
    monkeypatch.setattr(prometeu, "arma_local", lambda f: local)
    return chamados


def test_asclepio_tenta_o_local_primeiro_e_so_sobe_se_ele_falhar(monkeypatch):
    chamados = _asclepio(monkeypatch, "m:7b", False)
    cura.chamar_motor("p", {})
    assert chamados == ["m:7b"]
    chamados = _asclepio(monkeypatch, "m:7b", True)
    cura.chamar_motor("p", {})
    assert chamados == ["m:7b", "nvidia/x"]


def test_sem_local_testado_ninguem_vai_a_nuvem(monkeypatch, tmp_path):
    chamados = _asclepio(monkeypatch, "", False)
    with pytest.raises(cura.AgySemCota):
        cura.chamar_motor("p", {})
    with pytest.raises(nvidia.NvidiaErro):
        hercules.chamar_nvidia(tmp_path, "p")
    assert not chamados


@pytest.mark.parametrize("local_mexe, esperado", [(True, ["m:7b"]), (False, ["m:7b", "nvidia/x"])])
def test_hercules_so_sobe_se_o_local_nao_mudar_nada(monkeypatch, tmp_path, local_mexe, esperado):
    chamados = []

    def trabalhar(of, prompt, *, timeout_s, modelo):
        chamados.append(modelo)
        return "fiz"

    monkeypatch.setattr(prometeu, "arma_local", lambda f: "m:7b")
    monkeypatch.setattr(nvidia, "trabalhar", trabalhar)
    monkeypatch.setattr(nvidia, "Oficina", lambda *a, **k: None)
    monkeypatch.setattr(hercules, "_git", lambda *a, **k: SimpleNamespace(stdout=" M a.py" if local_mexe else ""))
    monkeypatch.setattr(hercules, "_mudou", lambda cwd: local_mexe)
    hercules.chamar_nvidia(tmp_path, "p")
    assert chamados == esperado


def test_odisseu_so_chama_o_claude_quando_o_local_falha(monkeypatch):
    chamados = []
    monkeypatch.setattr(odisseu, "_claude_agora", lambda: "claude/haiku")
    monkeypatch.setattr(odisseu, "_pedir_claude", lambda *a: chamados.append("claude") or {"ok": True, "response": "c"})
    for local, esperado in (({"ok": True, "response": "l"}, []), ({"ok": False, "adiado": True}, []),
                            ({"ok": False, "error": "vazio"}, ["claude"])):
        chamados.clear()
        monkeypatch.setattr(odisseu, "_pedir_local", lambda *a, **k: dict(local))
        odisseu.pedir_llm("p", "t")
        assert chamados == esperado


def test_arma_local_so_vale_modelo_instalado_e_com_nota(monkeypatch):
    placar = [{"model": m, "instalado": i, "aptidao": "liberado", "funcoes": {f: {"nota_pct": n}}}
              for m, i, f, n in (("fora:14b", False, "codigo_patch", 99), ("sem:7b", True, "juiz_kpi", 90),
                                 ("bom:7b", True, "codigo_patch", 60), ("melhor:14b", True, "codigo_patch", 70))]
    monkeypatch.setattr(arena_prometeu, "_placar_unificado", lambda *a: placar)
    monkeypatch.setattr(arena_prometeu, "acerto_na_esteira", lambda *a: {})
    assert prometeu.arma_local("codigo_patch") == "melhor:14b" and prometeu.arma_local("sql_dados") == ""
