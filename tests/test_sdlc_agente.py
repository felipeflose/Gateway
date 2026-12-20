import subprocess
import pytest
from fastapi.testclient import TestClient
from gateway import db, main, sdlc, sdlc_agente


class JiraFalso:
    def __init__(self):
        self.mov, self.com, self.tirou = [], [], []

    def mover(self, k, st):
        self.mov.append((k, st))

    def comentar(self, k, t):
        self.com.append((k, t))

    def tirar_label(self, k, l):
        self.tirou.append((k, l))


CARD = {"key": "KAN-9", "app": "demo", "spec": "docs/specs/KAN-9.md", "aceite": "true", "arquivos": ["a.py"]}


def _git(*a):
    subprocess.run(["git", *a], check=True, capture_output=True)


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    _git("init", "-b", "main", str(r))
    (r / "a.py").write_text("X = 1\n")
    _git("-C", str(r), "add", ".")
    _git("-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i")
    return r


def test_rodada_aprovado_commita_e_vai_para_revisao(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    (r / "docs/specs").mkdir(parents=True); (r / "docs/specs/KAN-9.md").write_text("x")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)
    monkeypatch.setattr(sdlc_agente, "_sdlc_cfg", lambda app: {"auto_aplicar": False}, raising=False)   # Parte 36: aqui testa o botão

    def executar(card, pasta, perguntar):
        w = sdlc.preparar(pasta, card["key"])
        (w / "a.py").write_text("X = 3\n")
        return {"status": "aprovado", "voltas": 1, "diff": "+X = 3", "motivo": ""}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar)
    j = JiraFalso()
    ex = sdlc_agente._rodada(j, cards=lambda: [CARD])
    assert ex["status"] == "aprovado"
    assert j.mov == [("KAN-9", "Em andamento"), ("KAN-9", "Em revisão")]
    assert db.kv_get("sdlc_execucoes")[0]["key"] == "KAN-9"
    log = subprocess.run(["git", "-C", str(r), "log", "--oneline", "esteira/KAN-9"], capture_output=True, text=True).stdout
    assert "KAN-9" in log                                             # o worktree foi commitado

    sdlc_agente.aplicar("KAN-9", j)                                   # o botão
    assert (r / "a.py").read_text() == "X = 3\n"
    assert j.mov[-1] == ("KAN-9", "Concluído")
    assert db.kv_get("sdlc_execucoes")[0]["status"] == "aplicado"
    with pytest.raises(sdlc.SdlcErro):
        sdlc_agente.aplicar("KAN-9", j)                               # já aplicado: recusa


def test_rodada_que_falha_devolve_o_card(tmp_path, monkeypatch):
    (tmp_path / "docs/specs").mkdir(parents=True); (tmp_path / "docs/specs/KAN-9.md").write_text("x")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: {"status": "falhou", "voltas": 3, "diff": "", "motivo": "x"})
    j = JiraFalso()
    assert sdlc_agente._rodada(j, cards=lambda: [CARD])["status"] == "falhou"
    assert j.mov == [("KAN-9", "Em andamento"), ("KAN-9", "Tarefas pendentes")]
    assert j.tirou == [("KAN-9", "pronto-para-ia")]


def test_card_de_app_sem_esteira_e_pulado_sem_mexer_no_jira():
    j = JiraFalso()
    assert sdlc_agente._rodada(j, cards=lambda: [dict(CARD, app="semesteira")])["status"] == "pulado"
    assert j.mov == [] and j.tirou == [] and j.com == []


def test_sem_card_nao_faz_nada():
    assert sdlc_agente._rodada(JiraFalso(), cards=lambda: [{"key": "KAN-1", "erro": "falta app"}]) is None


def test_rota_aplicar_pede_admin_e_recusa_nao_aprovado():
    cl = TestClient(main.app)
    assert cl.post("/v1/admin/sdlc/KAN-7/aplicar").status_code == 401
    r = cl.post("/v1/admin/sdlc/KAN-7/aplicar", headers={"Authorization": "Bearer admin-test"})
    assert r.status_code == 409


def test_agente_desligado_nos_testes():
    assert sdlc_agente.start_worker() is None


def test_rodada_com_diff_vazio_nao_quebra_git_commit_e_limpa_worktree(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    (r / "docs/specs").mkdir(parents=True)
    (r / "docs/specs/KAN-9.md").write_text("x")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)

    def executar_vazio(card, pasta, perguntar):
        sdlc.preparar(pasta, card["key"])
        return {"status": "aprovado", "voltas": 1, "diff": "", "motivo": ""}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar_vazio)
    j = JiraFalso()
    ex = sdlc_agente._rodada(j, cards=lambda: [CARD])
    assert ex["status"] == "falhou"
    assert "diff vazio" in ex["motivo"]
    assert j.mov == [("KAN-9", "Em andamento"), ("KAN-9", "Tarefas pendentes")]
    assert ("KAN-9", "pronto-para-ia") in j.tirou
    assert not (tmp_path / "sdlc" / "app" / "KAN-9").exists()
