import subprocess, sys

from gateway import db, sdlc, sdlc_agente, sdlc_laco
from gateway.sdlc_jira_mcp import JiraMcp

M = "=" * 3


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


def test_laco_guarda_o_log_inteiro_de_cada_volta(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    grande = "x" * 5000
    card = {"key": "KAN-1", "spec": "card", "arquivos": ["a.py"], "nivel": "senior",
            "aceite": f"{sys.executable} -c \"print('{grande}'); raise SystemExit(1)\""}
    res = sdlc_laco.executar(card, r, lambda m, p, **k: f"{M} a.py {M}\nX = 2\n{M} fim {M}")
    assert res["status"] == "falhou"
    assert "volta 1" in res["log"] and "volta 2" in res["log"] and "teste falhou" in res["log"]
    assert res["log"].count(grande) == 2


class J:
    def __init__(self):
        self.coments = []

    def mover(self, k, st):
        pass

    def comentar(self, k, t):
        self.coments.append(t)

    def tirar_label(self, k, l):
        pass


def test_falha_vai_para_o_jira_com_o_log_completo(tmp_path, monkeypatch):
    log = "linha do pytest\n" * 3000
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", lambda c, p, f: {
        "status": "falhou", "voltas": 4, "diff": "", "motivo": "teste falhou", "nivel": "senior",
        "modelo": "qwen2.5-coder:14b", "log": log})
    j = J()
    ex = sdlc_agente._rodada(j, cards=lambda: [{"key": "KAN-9", "app": "demo", "spec": "card", "aceite": "true",
                                                "arquivos": ["a.py"]}])
    assert ex["status"] == "falhou" and ex["log"] == log
    assert log in j.coments[-1] and "Log completo" in j.coments[-1]
    assert db.kv_get("sdlc_execucoes")[-1]["log"] == log


def test_erro_inesperado_manda_o_traceback(tmp_path, monkeypatch):
    def quebra(card, pasta, perguntar):
        raise RuntimeError("pasta sumiu")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", quebra)
    j = J()
    sdlc_agente._rodada(j, cards=lambda: [{"key": "KAN-8", "app": "demo", "spec": "card", "aceite": "true",
                                           "arquivos": ["a.py"]}])
    assert "Traceback" in j.coments[-1] and "pasta sumiu" in j.coments[-1]


def test_jira_rest_quebra_comentario_grande_sem_cortar(monkeypatch):
    j = sdlc_agente.Jira()
    feitos = []
    monkeypatch.setattr(j, "_req", lambda metodo, caminho, corpo=None: feitos.append(corpo))
    texto = "".join(str(i % 10) for i in range(70000))
    j.comentar("KAN-1", texto)
    assert len(feitos) == 3
    partes = [c["body"]["content"][0]["content"][0]["text"] for c in feitos]
    assert feitos[0]["body"]["content"][0]["type"] == "codeBlock"
    assert partes[0].startswith("(1/3)\n") and "".join(p.split("\n", 1)[1] for p in partes) == texto


def test_jira_mcp_quebra_comentario_grande_sem_cortar(monkeypatch):
    j = JiraMcp()
    pedidos = []
    monkeypatch.setattr(j, "_pedir", lambda t: pedidos.append(t))
    j.comentar("KAN-1", "a" * 9000)
    assert len(pedidos) == 3 and all("KAN-1" in p for p in pedidos)
    assert sum(p.count("a") for p in pedidos) >= 9000
