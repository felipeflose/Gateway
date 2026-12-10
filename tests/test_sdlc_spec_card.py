import subprocess
from gateway import sdlc, sdlc_laco, sdlc_agente

M = "=" * 3
DESC = "Mude X.\n**Spec:** card\n**Aceite:** `python3 -c 'import a; assert a.X == 3'`\n**Arquivos:** a.py\nX deve ser 3"


def test_card_guarda_a_descricao():
    issues = [{"key": "KAN-5", "fields": {"labels": ["sdlc", "demo", "pronto-para-ia"], "description": DESC}}]
    c = sdlc.cards_prontos(buscar=lambda jql: issues)[0]
    assert c["spec"] == "card" and "X deve ser 3" in c["descricao"]


def test_executar_usa_a_descricao_como_spec(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"], check=True, capture_output=True)
    prompts = []

    def perguntar(m, p, **k):
        prompts.append(p)
        return f"{M} a.py {M}\nX = 3\n{M} fim {M}" if len(prompts) == 1 else "APROVADO"

    card = {"key": "KAN-5", "spec": "card", "descricao": DESC, "aceite": "python3 -c 'import a; assert a.X == 3'", "arquivos": ["a.py"]}
    res = sdlc_laco.executar(card, r, perguntar)
    assert res["status"] == "aprovado" and "X deve ser 3" in prompts[0]


def test_rodada_nao_pula_card_com_spec_no_card(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    vistos = []
    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar",
                        lambda card, pasta, perguntar: vistos.append(card["key"]) or {"status": "falhou", "voltas": 1, "diff": "", "motivo": "x"})

    class J:
        def mover(self, k, s): pass
        def comentar(self, k, t): pass
        def tirar_label(self, k, l): pass

    sdlc_agente._rodada(J(), cards=lambda: [{"key": "KAN-5", "app": "demo", "spec": "card", "descricao": DESC}])
    assert vistos == ["KAN-5"]
