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


def test_sdlc_cfg_de_app_sem_registro():
    assert sdlc_agente._sdlc_cfg("nao-existe") == {}
