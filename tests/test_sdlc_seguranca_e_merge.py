"""Testes reais (end-to-end com bandit, detect-secrets e git) para gate fail-closed e merge seguro."""
import subprocess
import pytest
from gateway import db, sdlc, sdlc_agente, sdlc_seguranca


class JiraFalso:
    def __init__(self):
        self.mov, self.com, self.tirou = [], [], []

    def mover(self, k, st):
        self.mov.append((k, st))

    def comentar(self, k, t):
        self.com.append((k, t))

    def tirar_label(self, k, l):
        self.tirou.append((k, l))


def _git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)


def _repo(tmp_path):
    r = tmp_path / "app"
    r.mkdir()
    _git("init", "-b", "main", str(r))
    (r / "a.py").write_text("X = 1\n")
    _git("-C", str(r), "add", ".")
    _git("-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "init")
    return r


def test_gate_bloqueia_segredo_hardcoded_real(tmp_path):
    (tmp_path / "segredo.py").write_text('AWS_KEY = "AKIAIOSFODNN7EXAMPLE"\n')
    res = sdlc_seguranca.scan_seguranca_completo(tmp_path, arquivos=["segredo.py"])
    assert "detect-secrets" in res.scanners_executados
    assert len(res.segredos) >= 1
    assert sdlc_seguranca.bloquear_merge_se_inseguro(res) is True


def test_gate_bloqueia_vulnerabilidade_alta_bandit_real(tmp_path):
    (tmp_path / "vuln.py").write_text(
        'import subprocess\ndef run(cmd):\n    return subprocess.Popen(cmd, shell=True)\n'
    )
    res = sdlc_seguranca.scan_seguranca_completo(tmp_path, arquivos=["vuln.py"])
    assert "bandit" in res.scanners_executados
    assert any(v.severidade == "high" for v in res.vulnerabilidades)
    assert sdlc_seguranca.bloquear_merge_se_inseguro(res, limite_critico=0, limite_alto=0) is True


def test_gate_fail_closed_quando_scanner_ausente(tmp_path, monkeypatch):
    (tmp_path / "ok.py").write_text("X = 1\n")
    monkeypatch.setattr(sdlc_seguranca, "_binario", lambda nome: None)
    res = sdlc_seguranca.scan_seguranca_completo(tmp_path, arquivos=["ok.py"])
    assert res.erros_scanner
    assert sdlc_seguranca.bloquear_merge_se_inseguro(res, fail_closed=True) is True


def test_sbom_cyclonedx_gerado_para_requirements(tmp_path, monkeypatch):
    (tmp_path / "requirements.txt").write_text("pytest==9.0.0\n")
    # Evita rede no pip-audit durante teste unitário; valida geração real do SBOM CycloneDX
    monkeypatch.setattr(sdlc_seguranca.ScannerSeguranca, "_scan_sca", lambda self: None)
    res = sdlc_seguranca.scan_seguranca_completo(tmp_path, arquivos=["requirements.txt"])
    assert "cyclonedx-py" in res.scanners_executados
    assert res.sbom is not None
    assert res.sbom.get("bomFormat") == "CycloneDX"


def test_rodada_bloqueia_merge_com_segredo(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)
    monkeypatch.setattr(sdlc_agente, "_sdlc_cfg", lambda app: {"auto_aplicar": True})

    def executar(card, pasta, perguntar):
        w = sdlc.preparar(pasta, card["key"])
        (w / "a.py").write_text('AWS_KEY = "AKIAIOSFODNN7EXAMPLE"\n')
        return {"status": "aprovado", "voltas": 1, "diff": "+AWS_KEY", "motivo": ""}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar)
    j = JiraFalso()
    card = {"key": "KAN-SEC", "app": "demo", "spec": "card", "aceite": "true", "arquivos": ["a.py"]}
    ex = sdlc_agente._rodada(j, cards=lambda: [card])

    assert ex["status"] == "falhou_seguranca"
    assert (r / "a.py").read_text() == "X = 1\n"  # main intacta!
    assert ("KAN-SEC", "pronto-para-ia") in j.tirou


def test_aplicar_faz_rebase_quando_main_avancou_sem_conflito(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)
    monkeypatch.setattr(sdlc_agente, "_sdlc_cfg", lambda app: {"auto_aplicar": False})

    def executar(card, pasta, perguntar):
        w = sdlc.preparar(pasta, card["key"])
        (w / "a.py").write_text("X = 3\n")
        return {"status": "aprovado", "voltas": 1, "diff": "+X = 3", "motivo": ""}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar)
    j = JiraFalso()
    card = {"key": "KAN-RB", "app": "demo", "spec": "card", "aceite": "true", "arquivos": ["a.py"]}
    ex = sdlc_agente._rodada(j, cards=lambda: [card])
    assert ex["status"] == "aprovado"

    # Outro commit entra na main em arquivo diferente antes de aplicar()
    (r / "outro.py").write_text("Y = 2\n")
    _git("-C", str(r), "add", "outro.py")
    _git("-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "outro")

    sdlc_agente.aplicar("KAN-RB", j)
    assert (r / "a.py").read_text() == "X = 3\n"
    assert (r / "outro.py").read_text() == "Y = 2\n"


def test_aplicar_aborta_rebase_em_conflito_preservando_main(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)
    monkeypatch.setattr(sdlc_agente, "_sdlc_cfg", lambda app: {"auto_aplicar": False})

    def executar(card, pasta, perguntar):
        w = sdlc.preparar(pasta, card["key"])
        (w / "a.py").write_text("X = 3\n")
        return {"status": "aprovado", "voltas": 1, "diff": "+X = 3", "motivo": ""}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar)
    j = JiraFalso()
    card = {"key": "KAN-CF", "app": "demo", "spec": "card", "aceite": "true", "arquivos": ["a.py"]}
    sdlc_agente._rodada(j, cards=lambda: [card])

    # Conflito direto na mesma linha em main
    (r / "a.py").write_text("X = 999\n")
    _git("-C", str(r), "add", "a.py")
    _git("-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "conflito")

    with pytest.raises(sdlc.SdlcErro, match="conflito"):
        sdlc_agente.aplicar("KAN-CF", j)
    assert (r / "a.py").read_text() == "X = 999\n"


def test_app_sistema_com_bloco_sdlc_e_aceita_na_esteira(tmp_path):
    import json
    m = {"description": "Gateway core", "owner": "felipe", "sdlc": {"pasta": str(tmp_path)}}
    db.execute(
        "INSERT INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'sistema', 0, 0) "
        "ON CONFLICT(name) DO UPDATE SET manifest=excluded.manifest, status='sistema'",
        ("gateway", json.dumps(m)),
    )
    assert sdlc_agente._pasta("gateway") == tmp_path


def test_sdlc_py_passa_gate_seguranca_e_executa_operadores_shell(tmp_path):
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    res = sdlc_seguranca.scan_seguranca_completo(raiz, arquivos=["gateway/sdlc.py"])
    assert res.erros_scanner == []
    assert res.resumo.get("criticas", 0) == 0
    assert res.resumo.get("altas", 0) == 0
    assert res.segredos == []
    assert sdlc_seguranca.bloquear_merge_se_inseguro(res, limite_critico=0, limite_alto=0, fail_closed=True) is False
    out = sdlc.testar(tmp_path, "true && echo ok-shell")
    assert out["ok"] is True and "ok-shell" in out["saida"]

