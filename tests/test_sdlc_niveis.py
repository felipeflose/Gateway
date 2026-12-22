import subprocess

from gateway import sdlc, sdlc_laco

M = "=" * 3


def _repo(tmp_path):
    r = tmp_path / "app"; r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    return r


def _card(nivel):
    return {"key": "KAN-9", "app": "demo", "spec": "card", "descricao": "X deve ser 3",
            "aceite": "python3 -c 'import a; assert a.X == 3'", "arquivos": ["a.py"], "nivel": nivel}


def _bloco(x):
    return f"{M} a.py {M}\nX = {x}\n{M} fim {M}"


def test_junior_falha_e_sobe_para_pleno_sem_voltar(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    vistos = []

    def perguntar(modelo, prompt, **k):
        vistos.append(modelo)
        if modelo == sdlc_laco.LIDER:
            return "APROVADO"
        return _bloco(3 if modelo == "qwen2.5-coder:7b" else 2)

    res = sdlc_laco.executar(_card("junior"), _repo(tmp_path), perguntar)
    assert res["status"] == "aprovado" and res["nivel"] == "pleno" and res["modelo"] == "qwen2.5-coder:7b"
    assert vistos == ["qwen2.5-coder:3b", "qwen2.5-coder:3b", "qwen2.5-coder:7b", sdlc_laco.LIDER]
    assert res["voltas"] == 3


def test_senior_e_o_tech_lead_e_nao_se_aprova(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    vistos = []
    res = sdlc_laco.executar(_card("senior"), _repo(tmp_path),
                             lambda m, p, **k: vistos.append(m) or _bloco(3))
    assert res["status"] == "aprovado" and res["nivel"] == "senior" and vistos == [sdlc_laco.LIDER]
    assert "o teste é o portão" in res["motivo"]


def test_tech_lead_nunca_reprova(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    res = sdlc_laco.executar(_card("pleno"), _repo(tmp_path),
                             lambda m, p, **k: "REPROVADO: não gostei" if m == sdlc_laco.LIDER else _bloco(3))
    assert res["status"] == "aprovado" and res["motivo"].startswith("tech lead comentou sem ajustar")


def test_falha_em_todos_os_niveis(tmp_path, monkeypatch):
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    res = sdlc_laco.executar(_card("junior"), _repo(tmp_path), lambda m, p, **k: _bloco(2))
    assert res["status"] == "falhou" and res["voltas"] == 6 and res["nivel"] == "senior"


def test_card_le_o_nivel(monkeypatch):
    issue = {"key": "KAN-1", "fields": {"labels": ["sdlc", "demo", "pronto-para-ia"], "description":
             "**Spec:** card\n**Aceite:** `true`\n**Arquivos:** a.py\n**Nível:** Júnior\n**Pedido:** x"}}
    c = sdlc.cards_prontos(buscar=lambda jql: [issue])[0]
    assert c["nivel"] == "junior"
    assert "modelo_sugerido" not in c
    issue["fields"]["description"] = issue["fields"]["description"].replace("**Nível:** Júnior\n", "")
    assert sdlc.cards_prontos(buscar=lambda jql: [issue])[0]["nivel"] == "pleno"


def test_card_le_modelo_sugerido_e_laco_respeita_apenas_aprovados(tmp_path, monkeypatch):
    issue = {"key": "KAN-2", "fields": {"labels": ["sdlc", "demo", "pronto-para-ia"], "description":
             "**Spec:** card\n**Aceite:** `true`\n**Arquivos:** a.py\n**Nível:** Pleno\n**Modelo:** `phi4:14b`\n**Pedido:** x"}}
    c = sdlc.cards_prontos(buscar=lambda jql: [issue])[0]
    assert c["modelo_sugerido"] == "phi4:14b"

    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    monkeypatch.setattr(
        sdlc_laco,
        "_armas_da_esteira",
        lambda: {"junior": ["qwen2.5-coder:3b"], "pleno": ["qwen2.5-coder:7b"], "senior": ["qwen2.5-coder:14b", "phi4:14b"]},
    )

    # 1. Modelo aprovado pelo Prometeu em nível superior -> promove nível e prioriza o modelo sugerido
    vistos = []
    card_ok = _card("pleno")
    card_ok["modelo_sugerido"] = "phi4:14b"
    res_ok = sdlc_laco.executar(card_ok, _repo(tmp_path), lambda m, p, **k: vistos.append(m) or (_bloco(3) if m == "phi4:14b" else "APROVADO"))
    assert res_ok["status"] == "aprovado"
    assert res_ok["nivel"] == "senior"
    assert res_ok["modelo"] == "phi4:14b"
    assert vistos[0] == "phi4:14b"

    # 2. Modelo banido/não aprovado -> ignora sugestão e segue a ordem normal do Prometeu
    vistos2 = []
    repo2 = tmp_path / "app2"
    repo2.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(repo2)], check=True, capture_output=True)
    (repo2 / "a.py").write_text("X = 1\n")
    subprocess.run(["git", "-C", str(repo2), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo2), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"],
                   check=True, capture_output=True)
    card_ban = _card("pleno")
    card_ban["modelo_sugerido"] = "modelo-banido:9b"
    res_ban = sdlc_laco.executar(card_ban, repo2, lambda m, p, **k: vistos2.append(m) or (_bloco(3) if m == "qwen2.5-coder:7b" else "APROVADO"))
    assert res_ban["status"] == "aprovado"
    assert res_ban["nivel"] == "pleno"
    assert res_ban["modelo"] == "qwen2.5-coder:7b"
    assert vistos2[0] == "qwen2.5-coder:7b"
