"""Zeus aceita o que a esteira aprovou; com dúvida, chama o Felipe (25/12/2026)."""
import subprocess

import pytest

from gateway import db, whatsapp, zeus_aceite


def git(p, *a):
    subprocess.run(["git", "-C", str(p), *a], check=True, capture_output=True)


@pytest.fixture
def app(tmp_path):
    p = tmp_path / "app"
    (p / "tests").mkdir(parents=True)
    (p / "velho.py").write_text("".join(f"x{i} = {i}\n" for i in range(40)))
    (p / "tests" / "test_velho.py").write_text("def test_a():\n    assert 1\n")
    git(p, "init", "-b", "main")
    git(p, "config", "user.email", "t@t"), git(p, "config", "user.name", "t")
    git(p, "add", "-A"), git(p, "commit", "-m", "base")
    return p


def ramo(p, key, arquivos=None, apagar=()):
    git(p, "checkout", "-b", f"esteira/{key}")
    for nome, texto in (arquivos or {}).items():
        (p / nome).parent.mkdir(parents=True, exist_ok=True)
        (p / nome).write_text(texto)
    for nome in apagar:
        (p / nome).unlink()
    git(p, "add", "-A"), git(p, "commit", "-m", key), git(p, "checkout", "main")


def ex(key, **k):
    return {"key": key, "app": "app", "status": "aprovado", "inicio": 1.0, "motivo": "", **k}


def test_codigo_novo_com_teste_nao_tem_duvida(app):
    ramo(app, "K-1", {"novo.py": "a = 1\n", "tests/test_k1.py": "def test_k():\n    assert 1\n"})
    assert zeus_aceite.duvidas(app, ex("K-1")) == []


@pytest.mark.parametrize("arquivos,apagar,trecho", [
    ({"velho.py": "y = 1\n"}, (), "apaga"),
    ({}, ("velho.py",), "apaga o arquivo"),
    ({"tests/test_velho.py": "def test_a():\n    assert True\n"}, (), "teste que já existia"),
    ({"app/auth.py": "a = 1\n"}, (), "sensível"),
    ({"limpa.py": "import shutil\nshutil.rmtree('x')\n"}, (), "destrutivo"),
    ({"README.md": "# oi\n", "tests/test_doc.py": "def test_d():\n    assert 1\n"}, (), "só documento"),
])
def test_sinais_de_duvida(app, arquivos, apagar, trecho):
    ramo(app, "K-2", arquivos, apagar)
    assert any(trecho in d for d in zeus_aceite.duvidas(app, ex("K-2")))


def test_fora_da_main_sem_revisao_e_ramo_sumido(app):
    ramo(app, "K-3", {"novo.py": "a = 1\n"})
    assert any("revis" in d for d in zeus_aceite.duvidas(app, ex("K-3", motivo=zeus_aceite.SEM_LIDER + " x")))
    assert any("sumiu" in d for d in zeus_aceite.duvidas(app, ex("K-99")))
    git(app, "checkout", "-b", "outra")
    assert any("ramo outra" in d for d in zeus_aceite.duvidas(app, ex("K-3")))


def test_ronda_aplica_o_limpo_e_avisa_a_duvida_uma_vez_so(app, monkeypatch):
    ramo(app, "K-1", {"novo.py": "a = 1\n"})
    ramo(app, "K-2", {}, ("velho.py",))
    db.kv_set("sdlc_execucoes", [ex("K-1"), ex("K-2"), ex("K-3", status="falhou")])
    aplicados, avisos = [], []
    monkeypatch.setattr(whatsapp, "notify_admin", lambda t, **k: avisos.append(t) or True)

    def aplicar(key):
        aplicados.append(key)
        return {"status": "aplicado"}

    for _ in range(2):
        zeus_aceite.ronda(aplicar=aplicar, pasta=lambda a: app)
        db.kv_set("sdlc_execucoes", [ex("K-2")])
    assert aplicados == ["K-1"]
    assert len(avisos) == 1 and "K-2" in avisos[0]
    assert "K-2" in zeus_aceite.estado()


def test_falha_ao_aplicar_vira_duvida_e_nao_insiste(app, monkeypatch):
    ramo(app, "K-1", {"novo.py": "a = 1\n"})
    db.kv_set("sdlc_execucoes", [ex("K-1")])
    avisos, vezes = [], []
    monkeypatch.setattr(whatsapp, "notify_admin", lambda t, **k: avisos.append(t) or True)

    def aplicar(key):
        vezes.append(key)
        raise RuntimeError("conflito ao mergear")

    zeus_aceite.ronda(aplicar=aplicar, pasta=lambda a: app)
    zeus_aceite.ronda(aplicar=aplicar, pasta=lambda a: app)
    assert vezes == ["K-1"] and len(avisos) == 1 and "conflito" in avisos[0]


def test_o_que_foi_para_o_jano_nao_e_pedido_de_novo(app, monkeypatch):
    ramo(app, "K-1", {"novo.py": "a = 1\n"})
    db.kv_set("sdlc_execucoes", [ex("K-1")])
    vezes = []
    aplicar = lambda key: vezes.append(key) or {"status": "aprovado"}
    zeus_aceite.ronda(aplicar=aplicar, pasta=lambda a: app)
    zeus_aceite.ronda(aplicar=aplicar, pasta=lambda a: app)
    assert vezes == ["K-1"] and zeus_aceite.estado() == {}


def test_recusar_tira_da_espera_e_da_esteira():
    db.kv_set("sdlc_execucoes", [ex("K-1")])
    feito = []

    class Jira:
        def __getattr__(self, nome):
            return lambda *a: feito.append(nome)

    zeus_aceite.recusar("K-1", "apaga o parser", jira=Jira())
    assert db.kv_get("sdlc_execucoes")[0]["status"] == "reprovado"
    assert feito == ["tirar_label", "mover", "comentar"]
    with pytest.raises(ValueError):
        zeus_aceite.recusar("K-1", jira=Jira())


def test_teste_nao_enxerga_o_jano_de_verdade(monkeypatch):
    from pathlib import Path

    from gateway import jano
    monkeypatch.setattr(Path, "exists", lambda self: True)
    assert not jano.ativo()
