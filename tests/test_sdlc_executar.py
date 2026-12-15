import subprocess
from gateway import sdlc, sdlc_laco

M = "=" * 3      # o marcador dos blocos, montado aqui para não confundir o leitor de blocos


def _bloco(caminho, conteudo):
    return f"{M} {caminho} {M}\n{conteudo}{M} fim {M}"


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    (r / "docs/specs").mkdir(parents=True); (r / "docs/specs/KAN-9.md").write_text("X deve ser 3")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


CARD = {"key": "KAN-9", "app": "demo", "spec": "docs/specs/KAN-9.md",
        "aceite": "python3 -c 'import a; assert a.X == 3'", "arquivos": ["a.py"]}


def test_executar_corrige_na_segunda_volta_e_revisor_aprova(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    respostas = iter([_bloco("a.py", "X = 2\n"), _bloco("a.py", "X = 3\n"), "APROVADO"])
    res = sdlc_laco.executar(CARD, r, perguntar=lambda m, p, **k: next(respostas))
    assert res["status"] == "aprovado" and res["voltas"] == 2 and "+X = 3" in res["diff"]
    assert (r / "a.py").read_text() == "X = 1\n"                  # só o worktree mudou


def test_executar_falha_depois_de_4_voltas(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    res = sdlc_laco.executar(CARD, r, perguntar=lambda m, p, **k: _bloco("a.py", "X = 2\n"))
    assert res["status"] == "falhou" and res["voltas"] == 4      # pleno 2 + sênior 2 (Parte 35)


def test_revisor_reprova(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    respostas = iter([_bloco("a.py", "X = 3\n"), "REPROVADO: X deve ser 3 — faltou comentário"])
    res = sdlc_laco.executar(CARD, r, perguntar=lambda m, p, **k: next(respostas))
    assert res["status"] == "aprovado" and "comentário" in res["motivo"]   # Parte 35: o tech lead não reprova



def test_reprovacao_sem_justificativa_vira_aprovado(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    respostas = iter([_bloco("a.py", "X = 3\n"), "REPROVADO: não gostei"])
    res = sdlc_laco.executar(CARD, r, perguntar=lambda m, p, **k: next(respostas))
    assert res["status"] == "aprovado" and res["motivo"].startswith("tech lead comentou sem ajustar")


def test_executar_registra_cada_tentativa_do_card(tmp_path, monkeypatch):
    from gateway import db
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    r = _repo(tmp_path)
    respostas = iter([_bloco("a.py", "X = 2\n"), _bloco("a.py", "X = 3\n"), "APROVADO"])
    sdlc_laco.executar(CARD, r, perguntar=lambda m, p, **k: next(respostas))
    ps = db.kv_get("sdlc_partes")
    assert [p["ok"] for p in ps] == [False, True] and all(p["alvo"] == "KAN-9" for p in ps)
    assert len({p["spec"] for p in ps}) == 1 and ps[0]["erro"]
