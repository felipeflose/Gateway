import hashlib
from pathlib import Path
from gateway import sdlc_caixa


def _app(tmp_path, nome="app1", epico="KAN-9", sdlc=True):
    pasta = tmp_path / nome
    (pasta / "docs" / "specs" / "esteira").mkdir(parents=True)
    m = {"name": nome, "jira_epic": epico}
    if sdlc:
        m["sdlc"] = {"pasta": str(pasta), "testes": "true"}
    return {"name": nome, "manifest": m}, pasta / "docs" / "specs" / "esteira"


def _ass(app, caminho):
    return f"{app}:{caminho.name}:" + hashlib.sha1(caminho.read_bytes()).hexdigest()[:12]


def test_pendentes_acha_specs_novas_em_ordem(tmp_path):
    a, caixa = _app(tmp_path)
    (caixa / "b.md").write_text("B")
    (caixa / "a.md").write_text("A")
    (caixa / "nota.txt").write_text("x")
    p = sdlc_caixa.pendentes([a], [])
    assert [(x["app"], x["epico"], Path(x["caminho"]).name) for x in p] == [("app1", "KAN-9", "a.md"), ("app1", "KAN-9", "b.md")]
    assert p[0]["assinatura"] == _ass("app1", caixa / "a.md")


def test_pendentes_pula_feitas_e_app_sem_sdlc_ou_sem_epico(tmp_path):
    a, caixa = _app(tmp_path)
    (caixa / "a.md").write_text("A")
    b, cb = _app(tmp_path, "app2", sdlc=False)
    (cb / "x.md").write_text("X")
    c, cc = _app(tmp_path, "app3", epico="")
    (cc / "y.md").write_text("Y")
    assert sdlc_caixa.pendentes([a, b, c], [_ass("app1", caixa / "a.md")]) == []


def test_spec_mudou_volta_a_ser_pendente(tmp_path):
    a, caixa = _app(tmp_path)
    (caixa / "a.md").write_text("A")
    feita = _ass("app1", caixa / "a.md")
    (caixa / "a.md").write_text("A2")
    assert len(sdlc_caixa.pendentes([a], [feita])) == 1


def test_app_sem_pasta_de_caixa_e_ignorada(tmp_path):
    m = {"name": "z", "jira_epic": "KAN-1", "sdlc": {"pasta": str(tmp_path / "nao_existe"), "testes": "true"}}
    assert sdlc_caixa.pendentes([{"name": "z", "manifest": m}], []) == []


def test_rodar_cria_cards_e_marca_feitas(tmp_path):
    a, caixa = _app(tmp_path)
    (caixa / "a.md").write_text("A")
    (caixa / "b.md").write_text("B")
    chamadas = []

    def criar(app, epico, caminho):
        chamadas.append((app, epico, Path(caminho).name))
        if Path(caminho).name == "b.md":
            raise RuntimeError("jira caiu")
        return [{"key": "KAN-100"}]

    feitas, res = sdlc_caixa.rodar([a], ["velha"], criar)
    assert chamadas == [("app1", "KAN-9", "a.md"), ("app1", "KAN-9", "b.md")]
    assert feitas == ["velha", _ass("app1", caixa / "a.md")]          # b falhou: tenta de novo na próxima rodada
    assert res == [{"app": "app1", "spec": "a.md", "cards": ["KAN-100"], "erro": ""},
                   {"app": "app1", "spec": "b.md", "cards": [], "erro": "jira caiu"}]


def test_rodar_sem_nada_nao_chama(tmp_path):
    a, _ = _app(tmp_path)
    assert sdlc_caixa.rodar([a], [], lambda *x: 1 / 0) == ([], [])
