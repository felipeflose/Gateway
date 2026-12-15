import subprocess

from gateway import db, sdlc, sdlc_agente


class J:
    def __init__(self):
        self.mov = []

    def mover(self, k, st):
        self.mov.append((k, st))

    def comentar(self, k, t):
        pass

    def tirar_label(self, k, l):
        pass


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


def test_aprovado_faz_merge_sozinho_e_conclui(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)
    monkeypatch.setattr(sdlc_agente, "_sdlc_cfg", lambda app: {})

    def executar(card, pasta, perguntar):
        (sdlc.preparar(pasta, card["key"]) / "a.py").write_text("X = 3\n")
        return {"status": "aprovado", "voltas": 1, "diff": "+X = 3", "motivo": "", "nivel": "junior",
                "modelo": "qwen2.5-coder:3b"}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar)
    j = J()
    ex = sdlc_agente._rodada(j, cards=lambda: [{"key": "KAN-9", "app": "demo", "spec": "card", "aceite": "true",
                                                "arquivos": ["a.py"]}])
    assert ex["status"] == "aplicado" and (r / "a.py").read_text() == "X = 3\n"
    assert j.mov == [("KAN-9", "Em andamento"), ("KAN-9", "Em revisão"), ("KAN-9", "Concluído")]
    e = db.kv_get("sdlc_execucoes")[-1]
    assert e["status"] == "aplicado" and e["nivel"] == "junior" and e["modelo"] == "qwen2.5-coder:3b"
    assert db.kv_get("sdlc_agora")["etapa"] == "pronto"
    assert not (tmp_path / "sdlc" / r.name / "KAN-9").exists()
    branches = subprocess.run(["git", "-C", str(r), "branch", "--list", "esteira/KAN-9"], capture_output=True, text=True).stdout.strip()
    assert branches == ""


def test_aprovado_faz_merge_autonomo_quando_main_avancou(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)
    monkeypatch.setattr(sdlc_agente, "_sdlc_cfg", lambda app: {})

    def executar(card, pasta, perguntar):
        (sdlc.preparar(pasta, card["key"]) / "a.py").write_text("X = 4\n")
        # Enquanto o worktree trabalha em a.py, main recebe outro commit em b.py
        (pasta / "b.py").write_text("Y = 2\n")
        subprocess.run(["git", "-C", str(pasta), "add", "b.py"], check=True)
        subprocess.run(["git", "-C", str(pasta), "-c", "user.name=dev", "-c", "user.email=d@d", "commit", "-m", "main avancou"],
                       check=True, capture_output=True)
        return {"status": "aprovado", "voltas": 1, "diff": "+X = 4", "motivo": "", "nivel": "junior", "modelo": "qwen2.5-coder:3b"}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar)
    j = J()
    ex = sdlc_agente._rodada(j, cards=lambda: [{"key": "KAN-10", "app": "demo", "spec": "card", "aceite": "true",
                                                "arquivos": ["a.py"]}])
    assert ex["status"] == "aplicado"
    assert (r / "a.py").read_text() == "X = 4\n"
    assert (r / "b.py").read_text() == "Y = 2\n"
    assert not (tmp_path / "sdlc" / r.name / "KAN-10").exists()
    assert subprocess.run(["git", "-C", str(r), "branch", "--list", "esteira/KAN-10"], capture_output=True, text=True).stdout.strip() == ""


def test_falha_nos_testes_limpa_worktree_e_branch(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)
    monkeypatch.setattr(sdlc_agente, "_sdlc_cfg", lambda app: {})

    def executar(card, pasta, perguntar):
        sdlc.preparar(pasta, card["key"])
        return {"status": "falhou", "voltas": 1, "diff": "", "motivo": "pytest falhou", "nivel": "junior", "modelo": "m"}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", executar)
    j = J()
    ex = sdlc_agente._rodada(j, cards=lambda: [{"key": "KAN-11", "app": "demo", "spec": "card", "aceite": "true",
                                                "arquivos": ["a.py"]}])
    assert ex["status"] == "falhou"
    assert not (tmp_path / "sdlc" / r.name / "KAN-11").exists()
    assert subprocess.run(["git", "-C", str(r), "branch", "--list", "esteira/KAN-11"], capture_output=True, text=True).stdout.strip() == ""


def test_limpar_orfaos_remove_mergeados_e_preserva_nao_mergeados(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    # Branch mergeada + worktree limpo -> deve ser removida
    sdlc.preparar(r, "KAN-12")
    # Branch com commit não mergeado -> deve ser preservada
    wt13 = sdlc.preparar(r, "KAN-13")
    (wt13 / "novo.txt").write_text("trabalho\n")
    subprocess.run(["git", "-C", str(wt13), "add", "novo.txt"], check=True)
    subprocess.run(["git", "-C", str(wt13), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "pendente"],
                   check=True, capture_output=True)

    res = sdlc.limpar_orfaos(r)
    assert res["worktrees_removidos"] >= 1
    assert subprocess.run(["git", "-C", str(r), "branch", "--list", "esteira/KAN-12"], capture_output=True, text=True).stdout.strip() == ""
    assert "esteira/KAN-13" in subprocess.run(["git", "-C", str(r), "branch", "--list", "esteira/KAN-13"], capture_output=True, text=True).stdout


def test_sdlc_cfg_de_app_sem_registro():
    assert sdlc_agente._sdlc_cfg("nao-existe") == {}
