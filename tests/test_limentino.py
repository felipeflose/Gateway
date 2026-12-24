import json

import pytest

from gateway import jano, limentino


@pytest.fixture
def mundo(tmp_path, monkeypatch):
    vivo = {"qa": False, "dev": False}
    monkeypatch.setattr(jano, "PROD", tmp_path / "prod")
    monkeypatch.setattr(jano, "QA", tmp_path / "qa")

    def subir(amb, est):
        vivo[amb], est["pid"] = True, 1
        return ""

    def descer(amb, est):
        vivo[amb], est["pid"] = False, 0

    monkeypatch.setattr(limentino, "_subir", subir)
    monkeypatch.setattr(limentino, "_descer", descer)
    return vivo


def test_so_desliga_quando_ninguem_usa(mundo):
    limentino.ligar("qa", "atlas"), limentino.ligar("qa", "felipe")
    assert limentino.desligar("qa", "atlas")["ligado"] and mundo["qa"]
    assert not limentino.desligar("qa", "felipe")["ligado"] and not mundo["qa"]


def test_uso_vencido_desliga_sozinho(mundo):
    limentino.ligar("dev", "atlas")
    limentino.varrer()
    assert mundo["dev"]
    limentino.varrer(agora=10**12)
    assert not mundo["dev"]


def test_entrega_solta_o_qa_e_retoma_para_quem_estava_olhando(mundo):
    limentino.ligar("qa", "felipe")
    limentino.soltar_qa()
    assert not mundo["qa"]
    limentino.retomar_qa()
    assert mundo["qa"]


def test_prod_nao_se_liga_nem_desliga_e_fora_do_qa_real_nenhum_banco_e_tocado(mundo, monkeypatch):
    for f in (limentino.ligar, limentino.desligar):
        with pytest.raises(ValueError):
            f("prod", "x")
    monkeypatch.setattr(limentino.subprocess, "run", lambda *a, **k: pytest.fail("tocou em banco"))
    assert limentino.copiar_dados() == ""


def test_nunca_mata_processo_que_nao_e_o_do_ambiente(tmp_path, monkeypatch):
    monkeypatch.setattr(jano, "QA", tmp_path)
    monkeypatch.setattr(limentino, "_sh", lambda *c: "python -m gateway.main" if c[0] == "ps" else "n/outra/pasta\n")
    assert not limentino._e_meu("qa", 123)
    monkeypatch.setattr(limentino, "_sh", lambda *c: "python -m gateway.main" if c[0] == "ps" else f"n{tmp_path}\n")
    assert limentino._e_meu("qa", 123)


def test_acha_o_lsof_com_o_path_curto_do_launchd(monkeypatch):
    monkeypatch.setenv("PATH", "/opt/homebrew/bin")
    assert "lsof" in limentino._sh("which", "lsof")


def test_manual_regravado_pelo_qa_nao_trava_a_entrega(tmp_path, monkeypatch):
    g = lambda *a: jano._git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", *a)  # noqa: E731
    g("init", "-q", "-b", "main")
    for d in ("docs/playbooks", "docs/diagramas"):
        (tmp_path / d).mkdir(parents=True)
        (tmp_path / d / "x.md").write_text("a\n")
    g("add", "-A"), g("commit", "-qm", "a")
    (tmp_path / "docs/playbooks/x.md").write_text("b\n")
    monkeypatch.setattr(jano, "QA", tmp_path)
    monkeypatch.setattr(jano, "PROD", tmp_path / "prod")
    monkeypatch.setattr(limentino, "QA_DE_VERDADE", tmp_path)
    limentino.soltar_qa()
    assert g("status", "--porcelain", "--untracked-files=no").stdout == ""


def test_agenda_abre_dev_de_hora_em_hora_e_qa_a_cada_duas(mundo, tmp_path, monkeypatch):
    monkeypatch.setattr(limentino, "QA_DE_VERDADE", tmp_path / "qa")
    abertos = []
    monkeypatch.setattr(limentino, "ligar", lambda amb, quem, segundos=0: abertos.append((amb, quem)) or {"ok": True})
    for agora in (10_000, 10_060, 13_600, 17_200):
        limentino.agendar(agora)
    assert abertos == [("qa", "agenda"), ("dev", "agenda"), ("dev", "agenda"), ("qa", "agenda"), ("dev", "agenda")]


def test_agenda_fica_quieta_fora_do_qa_de_verdade(mundo, monkeypatch):
    monkeypatch.setattr(limentino, "ligar", lambda *a: pytest.fail("ligou fora da prod"))
    limentino.agendar(10_000)


def test_a_janela_vencida_fecha_sem_esperar_a_fila_esvaziar(monkeypatch):
    """Com o Jano entregando sem parar, o `varrer` não roda: quem fecha é o `agendar`, entre uma entrega e outra."""
    fechados = []
    monkeypatch.setattr(limentino.jano, "QA", limentino.QA_DE_VERDADE)
    monkeypatch.setattr(limentino, "_descer", lambda amb, est: (fechados.append(amb), est.update(pid=0)))
    for amb in limentino.AMBS:
        limentino._gravar(amb, {"pid": 1, "usos": {"agenda": 50 if amb == "dev" else 10**10}, "agenda": 10**10})
    limentino.agendar(agora=100)
    assert fechados == ["dev"]


def test_o_dev_nao_espera_a_entrega_do_jano(monkeypatch):
    """Com o Jano entregando (trava dele presa), o DEV ainda abre e fecha na hora; o QA diz que está ocupado."""
    import fcntl
    fechados = []
    monkeypatch.setattr(limentino.jano, "QA", limentino.QA_DE_VERDADE)
    monkeypatch.setattr(limentino, "_descer", lambda amb, est: (fechados.append(amb), est.update(pid=0)))
    limentino._gravar("dev", {"pid": 1, "usos": {"agenda": 1}, "agenda": 10**10})
    assert not limentino._com_o_jano()
    with open(limentino._trava("qa"), "w") as entrega:
        fcntl.flock(entrega, fcntl.LOCK_EX)
        assert limentino._com_o_jano()
        limentino.relogio()                   # se pedisse a trava da entrega, ficaria parado aqui
    assert fechados == ["dev"]
