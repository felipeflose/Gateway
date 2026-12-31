import json

from gateway import db, linceu

FONTE = "def soma(a, b):\n    total = a - b\n    return total\n"


def _app(tmp_path, monkeypatch):
    (tmp_path / "calc.py").write_text(FONTE)
    (tmp_path / "tests").mkdir()
    m = {"pasta": str(tmp_path), "sdlc": {"pasta": str(tmp_path), "testes": ".venv/bin/python -m pytest -q"},
         "jira": {"parents": ["KAN-1"]}}
    monkeypatch.setattr(linceu, "_apps", lambda: {"calc": m})
    monkeypatch.setattr(linceu.odisseu, "_apps_com_sdlc", lambda: {"calc": m})
    monkeypatch.setattr(linceu, "frentes", lambda: [{"id": "calc", "app": "calc", "foco": "x", "dados": lambda: ""}])
    return m


def _bug(**k):
    return {"titulo": "soma subtrai", "arquivo": "calc.py", "teste": "tests/test_bug_soma.py", "severidade": "alta",
            "o_que": "soma subtrai em vez de somar", "cenario": "soma(2, 2) -> 0", "assinatura": "soma(a, b) -> número",
            "exemplo": "soma(2, 2) -> 4", "passos": ["trocar o sinal"], "trecho_atual": "    total = a - b",
            "trecho_novo": "    total = a + b", **k}


def _http(chamadas, confirma=True):
    def fake(caminho, corpo=None, timeout=60):
        chamadas.append((caminho, corpo))
        if caminho.endswith("/pode"):
            return {"pode": True}
        if caminho == "/v1/ai/generate":
            return {"status": "completed", "response": json.dumps({"confirma": confirma, "porque": "vi"})}
        return {"chaves": ["KAN-9"]}
    return fake


def test_bug_confirmado_vira_card_sem_label_de_execucao(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    chamadas = []
    monkeypatch.setattr(linceu, "_http", _http(chamadas))
    monkeypatch.setattr(linceu, "_claude", lambda p, pasta: json.dumps({"bugs": [_bug()]}))
    assert linceu.cacar()["cards"] == ["KAN-9"]
    card = next(c for u, c in chamadas if u == "/v1/jira/issues")["cards"][0]
    assert card["tipo"] == "Bug" and "pronto-para-ia" not in card["labels"]
    assert "Arquivos: calc.py, tests/test_bug_soma.py (novo)" in card["description"]
    assert card["description"].startswith("{code:none}\n") and card["description"].endswith("\n{code}")
    # rodar de novo não duplica
    assert linceu.cacar()["cards"] == []


def test_alucinacao_e_acusacao_derrubada_nao_viram_card(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    chamadas = []
    monkeypatch.setattr(linceu, "_http", _http(chamadas, confirma=False))
    bugs = [_bug(trecho_atual="    nada disso existe"), _bug(arquivo="../fora.py"), _bug()]
    monkeypatch.setattr(linceu, "_claude", lambda p, pasta: json.dumps({"bugs": bugs}))
    assert linceu.cacar()["cards"] == []
    assert not any(u == "/v1/jira/issues" for u, _ in chamadas)
    assert sum(u == "/v1/ai/generate" for u, _ in chamadas) == 1      # o que o código desmente não gasta o N2


def test_sem_o_zeus_nao_age(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    monkeypatch.setattr(linceu, "_http", lambda *a, **k: {"pode": False})
    monkeypatch.setattr(linceu, "_claude", lambda *a: (_ for _ in ()).throw(AssertionError("não podia caçar")))
    assert linceu.cacar()["motivo"] == "zeus"


def test_so_libera_o_que_o_odisseu_revisou(monkeypatch):
    db.kv_set(linceu.KV_BUGS, {"a": {"status": "card", "card": "KAN-1", "ts": 1, "app": None},
                              "b": {"status": "card", "card": "KAN-2", "ts": 2, "app": None}})
    monkeypatch.setattr(linceu, "_zeus", lambda p: True)
    postas = []

    class Jira:
        def ler(self, key):
            return {"fields": {"labels": ["formato-novo"] if key == "KAN-1" else []}}

        def adicionar_label(self, key, label):
            postas.append((key, label))

    assert linceu.liberar(Jira()) == ["KAN-1"]
    assert postas == [("KAN-1", "pronto-para-ia")]
    assert linceu.liberar(Jira()) == []
