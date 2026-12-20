"""🔥 Forja do Prometeu: prova os modelos da NVIDIA e dá a ordem só ao Hércules e ao Asclépio (Felipe, 19/12/2026)."""
import subprocess
import time

import pytest

from gateway import cura, db, forja_nvidia, hercules, nvidia

KIMI, QWEN, GLM = forja_nvidia.CANDIDATOS


def test_so_hercules_e_asclepio_recebem():
    assert forja_nvidia.armas("codigo", "hercules")[0] == KIMI
    assert forja_nvidia.armas("json", "asclepio")[0] == KIMI
    for quem in ("cerbero", "atlas", "prometeu", "falador", ""):
        with pytest.raises(forja_nvidia.SemAcesso):
            forja_nvidia.armas("codigo", quem)


def test_quem_falhou_desce_e_vai_pro_tartaro():
    forja_nvidia.relatar(KIMI, "codigo", "hercules", False, 300, "não respondeu em 300 s")
    forja_nvidia.relatar(QWEN, "codigo", "prometeu", True, 1.2)
    assert forja_nvidia.armas("codigo", "hercules") == [QWEN, GLM, KIMI], "ok, sem prova, falhou (último recurso)"
    assert forja_nvidia.armas("json", "asclepio")[0] == KIMI, "cada necessidade tem a sua prova"
    e = db.one("SELECT origem, agente, modelo FROM tartaro_erros WHERE origem='nvidia'")
    assert e and e["agente"] == "prometeu" and e["modelo"] == KIMI
    # a prova vence: o Kimi volta a responder e volta ao topo
    forja_nvidia.relatar(KIMI, "codigo", "prometeu", True, 20)
    assert forja_nvidia.armas("codigo", "hercules")[0] == KIMI
    # prova velha não conta
    assert forja_nvidia.armas("codigo", "hercules", agora=time.time() + 3 * 3600) == [KIMI, QWEN, GLM]


def test_hercules_nao_persegue_erro_da_nuvem():
    assert "nvidia" in hercules.NAO_PERSEGUE


def test_prova_codigo_exige_ferramenta_e_json_exige_resposta_certa(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-teste")
    def conversar(msgs, ferramentas=None, modelo=None, **k):
        if modelo == KIMI:
            raise nvidia.NvidiaErro("NVIDIA não respondeu em 90 s")
        nome = "ler" if modelo == QWEN else "outra"
        return {"tool_calls": [{"function": {"name": nome, "arguments": "{}"}}]}
    def pedir_json(p, schema, modelo=None, **k):
        return {"capital": "Brasília" if modelo != GLM else "Paris"}
    monkeypatch.setattr(forja_nvidia.nvidia, "conversar", conversar)
    monkeypatch.setattr(forja_nvidia.nvidia, "pedir_json", pedir_json)
    r = {(x["modelo"], x["necessidade"]): x["ok"] for x in forja_nvidia.provar_todos()}
    assert r == {(KIMI, "codigo"): False, (KIMI, "json"): True, (QWEN, "codigo"): True, (QWEN, "json"): True,
                 (GLM, "codigo"): False, (GLM, "json"): False}
    assert forja_nvidia.armas("codigo", "hercules")[0] == QWEN
    p = forja_nvidia.painel()
    assert p["acesso"] == ["hercules", "asclepio"] and p["armas"]["codigo"][0]["modelo"] == QWEN


def test_sem_chave_nao_prova(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "")
    assert forja_nvidia.provar_todos() == []


def test_hercules_passa_para_o_proximo_modelo_com_a_copia_limpa(tmp_path, monkeypatch):
    r = tmp_path / "copia"
    (r / "gateway").mkdir(parents=True)
    (r / "gateway" / "a.py").write_text("x = 1\n")
    for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "b"]):
        subprocess.run(["git", *c], cwd=r, check=True)
    usados = []
    def trabalhar(of, prompt, modelo=None, **k):
        usados.append(modelo)
        if modelo == KIMI:
            (r / "gateway" / "a.py").write_text("x = 'lixo do kimi'\n")
            (r / "gateway" / "novo.py").write_text("lixo\n")
            raise nvidia.NvidiaErro("NVIDIA não respondeu em 300 s")
        assert (r / "gateway" / "a.py").read_text() == "x = 1\n" and not (r / "gateway" / "novo.py").exists()
        return '{"causa": "c"}'
    monkeypatch.setattr(hercules.nvidia, "trabalhar", trabalhar)
    out = _chamar_nvidia_real()(r, "p")
    assert usados == [KIMI, QWEN] and out["modelo"] == QWEN
    assert forja_nvidia.armas("codigo", "hercules")[0] == QWEN, "o Hércules contou ao Prometeu"


def _chamar_nvidia_real():
    from tests.test_hercules import CHAMAR_NVIDIA
    return CHAMAR_NVIDIA


def test_asclepio_passa_para_o_proximo_modelo(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-teste")
    usados = []
    def pedir_json(p, schema, modelo=None, **k):
        usados.append(modelo)
        if modelo == KIMI:
            raise nvidia.NvidiaErro("NVIDIA não respondeu em 300 s")
        return {"ok": True}
    monkeypatch.setattr(cura.nvidia, "pedir_json", pedir_json)
    cura._USADOS.clear()
    assert cura.chamar_motor("p", {"type": "object"}) == {"ok": True}
    assert usados == [KIMI, QWEN] and cura._USADOS == ["nvidia"]
    assert forja_nvidia.armas("json", "asclepio")[0] == QWEN


def test_gateway_fora_nao_culpa_modelos_nem_polui_tartaro(tmp_path, monkeypatch):
    """Gateway local fora do ar não rebaixa modelos da NVIDIA no Prometeu nem abre erro no Tártaro."""
    r = tmp_path / "copia"
    (r / "gateway").mkdir(parents=True)
    (r / "gateway" / "a.py").write_text("x = 1\n")
    for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "b"]):
        subprocess.run(["git", *c], cwd=r, check=True)
    usados = []
    def trabalhar(of, prompt, modelo=None, **k):
        usados.append(modelo)
        (r / "gateway" / "a.py").write_text("sujeira\n")
        raise nvidia.GatewayForaErro("Gateway fora do ar, sem fila para chegar ao modelo: [Errno 61] Connection refused")
    monkeypatch.setattr(hercules.nvidia, "trabalhar", trabalhar)
    with pytest.raises(nvidia.GatewayForaErro, match="Gateway fora do ar"):
        _chamar_nvidia_real()(r, "p")
    assert usados == [KIMI]
    assert (r / "gateway" / "a.py").read_text() == "x = 1\n"
    assert forja_nvidia.armas("codigo", "hercules") == [KIMI, QWEN, GLM]
    assert db.one("SELECT COUNT(*) n FROM tartaro_erros WHERE origem='nvidia'")["n"] == 0

    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-teste")
    usados.clear()
    def pedir_json(p, schema, modelo=None, **k):
        usados.append(modelo)
        raise nvidia.GatewayForaErro("Gateway fora do ar, sem fila para chegar ao modelo: [Errno 61] Connection refused")
    monkeypatch.setattr(cura.nvidia, "pedir_json", pedir_json)
    monkeypatch.setattr(cura, "chamar_agy", lambda p, schema, **k: {"ok": True})
    cura._USADOS.clear()
    assert cura.chamar_motor("p", {"type": "object"}) == {"ok": True}
    assert usados == [KIMI] and cura._USADOS == ["agy"]
    assert forja_nvidia.armas("json", "asclepio") == [KIMI, QWEN, GLM]

    cura._anotar_cota("Resets in 1h")
    with pytest.raises(cura.AgySemCota, match="Gateway fora do ar"):
        cura.chamar_motor("p", {"type": "object"})

    forja_nvidia.relatar(KIMI, "codigo", "hercules", False, 0.1, "Gateway fora do ar, sem fila")
    assert db.one("SELECT COUNT(*) n FROM tartaro_erros WHERE origem='nvidia'")["n"] == 0
