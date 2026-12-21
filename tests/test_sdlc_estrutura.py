"""Testes estruturais da Esteira SDLC: perfil com teto, InfraFilaErro, parser, portão de entrada, suíte pré-merge e watcher."""
from __future__ import annotations

import io
import json
import subprocess
from pathlib import Path

import pytest

from gateway import db, odisseu, sdlc, sdlc_agente, sdlc_laco, sdlc_parte, sdlc_perfil, sdlc_validar, sdlc_watch


def test_perfil_texto_respeita_teto_de_avisos_e_caracteres():
    for i in range(35):
        sdlc_perfil.avisar("coder:14b", f"aviso_{i}_" + ("x" * 300), f"P{i}")
    av_db = sdlc_perfil.perfil("coder:14b")["avisos"]
    assert len(av_db) <= sdlc_perfil.MAX_PERFIL_DB
    txt = sdlc_perfil.texto("coder:14b")
    assert len(txt) < 2000
    assert f"aviso_34_" in txt
    assert "aviso_0_" not in txt


def test_pedir_desconta_perfil_e_levanta_infra_fila_erro(monkeypatch):
    for i in range(8):
        sdlc_perfil.avisar("coder:14b", f"regra_{i}_" + ("y" * 200), f"P{i}")

    enviados = []

    class _Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    def _ok(req, timeout=None):
        enviados.append(json.loads(req.data))
        return _Resp(json.dumps({"response": "ok"}).encode())

    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", _ok)
    assert sdlc_parte.pedir("coder:14b", "PROMPT CURTO", 0.2) == "ok"
    opts = enviados[0]["options"]
    assert opts["num_predict"] <= 8192 - 400 - int(len(enviados[0]["prompt"]) / 2.7)

    import urllib.error

    def _erro_500(req, timeout=None):
        raise urllib.error.HTTPError(
            req.full_url,
            500,
            "Internal Server Error",
            {},
            io.BytesIO(json.dumps({"detail": "SSD com 6.2 GB livres (mínimo 15.0)"}).encode()),
        )

    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", _erro_500)
    with pytest.raises(sdlc.InfraFilaErro, match="SSD"):
        sdlc_parte.pedir("coder:14b", "PROMPT", 0.2)


def test_dividir_arquivos_niveis_e_resolver_app():
    raw = "core/prompt_documento.py (novo), tests/test_prompt_documento.py (novo, vem do git; não escreva)"
    assert sdlc.dividir_arquivos(raw) == ["core/prompt_documento.py", "tests/test_prompt_documento.py"]
    assert sdlc.normalizar_nivel("1") == "junior"
    assert sdlc.normalizar_nivel("2") == "pleno"
    assert sdlc.normalizar_nivel("3") == "senior"

    db.execute(
        "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 0, 0)",
        ("investigador", json.dumps({"sdlc": {"pasta": "~/Investigador"}, "jira_epic": "KAN-50"})),
    )
    cards = sdlc.cards_prontos(
        buscar=lambda jql: [
            {
                "key": "KAN-101",
                "fields": {
                    "labels": ["sdlc", "auto-melhoria", "Investigador", "pronto-para-ia"],
                    "description": "**Spec:** card\n**Nível:** 2\n**Arquivos:** " + raw + "\n**Aceite:** `pytest -q tests/test_prompt_documento.py`",
                },
            }
        ]
    )
    assert cards[0]["app"] == "investigador"
    assert cards[0]["nivel"] == "pleno"
    assert cards[0]["arquivos"] == ["core/prompt_documento.py", "tests/test_prompt_documento.py"]


def test_testar_rejeita_pytest_skipped_sem_passed(tmp_path):
    (tmp_path / "test_skip.py").write_text(
        "import pytest\npytest.skip('nao aplicado', allow_module_level=True)\n\ndef test_x():\n    assert True\n"
    )
    import sys

    res = sdlc.testar(tmp_path, f"{sys.executable} -m pytest -q test_skip.py")
    assert res["ok"] is False
    assert "ACEITE INVÁLIDO" in res["saida"] or "skipped" in res["saida"].lower()


def test_odisseu_e_portao_entrada_barram_placeholder_e_teste_ausente(tmp_path):
    (tmp_path / "app.py").write_text("X = 1\n")
    ok, mot = sdlc_validar.validar_card_entrada(
        {"arquivos": ["tests/test_x.py"], "aceite": "pytest -q tests/test_x.py", "spec": "card"},
        tmp_path,
    )
    assert ok is False and "placeholder" in mot

    ok2, mot2 = sdlc_validar.validar_card_entrada(
        {"arquivos": ["app.py"], "aceite": "pytest -q tests/test_sumiu.py", "spec": "card"},
        tmp_path,
    )
    assert ok2 is False and "test_sumiu.py" in mot2

    db.execute(
        "INSERT OR IGNORE INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 0, 0)",
        ("demo", json.dumps({"sdlc": {"pasta": str(tmp_path)}, "jira_epic": "KAN-99"})),
    )
    aud = odisseu.auditar_card(
        {
            "key": "KAN-55",
            "fields": {
                "summary": "Placeholder",
                "labels": ["demo", "sdlc"],
                "description": (
                    "**Pedido:** algo\n**Spec:** card\n**Arquivos:** tests/test_x.py (novo)\n"
                    "**Aceite:** pytest -q tests/test_x.py\n**O QUE:** x\n**PASSOS:** y\n**NÃO FAÇA:** z"
                ),
            },
        }
    )
    assert aud["pronto"] is False
    assert any("placeholder" in p for p in aud["problemas"])


def test_infra_adiada_mantem_pronto_para_ia_e_nao_suja_perfil(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text("X = 1\n")
    (tmp_path / "docs/specs").mkdir(parents=True)
    (tmp_path / "docs/specs/K.md").write_text("x")

    class _Jira:
        def __init__(self):
            self.mov, self.com, self.tirou = [], [], []

        def mover(self, k, st):
            self.mov.append((k, st))

        def comentar(self, k, t):
            self.com.append((k, t))

        def tirar_label(self, k, l):
            self.tirou.append((k, l))

    from gateway import arena_prometeu
    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: tmp_path)
    monkeypatch.setattr(arena_prometeu, "armas_por_nivel", lambda n, padrao=(), **_: ["coder:7b"])

    def _infra_fail(*a, **k):
        raise sdlc.InfraFilaErro("SSD com 6.0 GB livres")

    monkeypatch.setattr(sdlc_agente, "_perguntar", _infra_fail)
    monkeypatch.setattr(sdlc_laco, "preparar", lambda p, k: tmp_path)

    j = _Jira()
    card = {"key": "KAN-88", "app": "demo", "spec": "docs/specs/K.md", "aceite": "true", "arquivos": ["a.py"]}
    ex = sdlc_agente._rodada(j, cards=lambda: [card])
    assert ex["status"] == "infra_adiada"
    assert j.tirou == []
    assert ("KAN-88", "Tarefas pendentes") in j.mov
    assert sdlc_perfil.perfil("coder:7b") == {"avisos": []}


def test_suite_completa_bloqueia_merge_quando_falha(tmp_path, monkeypatch):
    r = tmp_path / "app"
    r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "a.py").write_text("X = 1\n")
    (r / "docs/specs").mkdir(parents=True)
    (r / "docs/specs/KAN-70.md").write_text("x")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "i"], check=True, capture_output=True)

    class _Jira:
        def __init__(self):
            self.mov, self.com, self.tirou = [], [], []

        def mover(self, k, st):
            self.mov.append((k, st))

        def comentar(self, k, t):
            self.com.append((k, t))

        def tirar_label(self, k, l):
            self.tirou.append((k, l))

    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    monkeypatch.setattr(sdlc_agente, "_pasta", lambda app: r)
    monkeypatch.setattr(sdlc_agente, "_sdlc_cfg", lambda app: {"auto_aplicar": True, "testes": "false"})

    def _exec(card, pasta, perguntar):
        w = sdlc.preparar(pasta, card["key"])
        (w / "a.py").write_text("X = 2\n")
        return {"status": "aprovado", "voltas": 1, "diff": "+X = 2", "motivo": ""}

    monkeypatch.setattr(sdlc_agente.sdlc_laco, "executar", _exec)
    j = _Jira()
    card = {"key": "KAN-70", "app": "demo", "spec": "docs/specs/KAN-70.md", "aceite": "true", "arquivos": ["a.py"]}
    ex = sdlc_agente._rodada(j, cards=lambda: [card])
    assert ex["status"] == "falhou_suite"
    assert (r / "a.py").read_text() == "X = 1\n"
    assert ("KAN-70", "pronto-para-ia") in j.tirou


def test_watch_puro_python_detecta_spec_e_acorda(tmp_path, monkeypatch):
    caixa = tmp_path / "app" / "docs" / "specs" / "esteira"
    caixa.mkdir(parents=True)
    spec = caixa / "nova.md"
    spec.write_text("# Nova\n")

    monkeypatch.setattr(
        sdlc_watch,
        "_pastas_caixa",
        lambda: [({"name": "app", "manifest": {"sdlc": {"pasta": str(tmp_path / "app")}, "jira_epic": "KAN-1"}}, caixa)],
    )
    sdlc_watch._mtimes_vistos.clear()
    acordou = []
    monkeypatch.setattr(sdlc_agente, "acordar", lambda: acordou.append(True))
    monkeypatch.setattr(sdlc_watch, "caixa_passar", lambda j: [{"app": "app", "spec": "nova.md", "cards": ["KAN-123"]}])

    criados = sdlc_watch.varrer_caixas_uma_vez(jira_factory=lambda: object())
    assert criados == 1
    assert acordou == [True]
    # Sem nova alteração de mtime -> 0
    assert sdlc_watch.varrer_caixas_uma_vez(jira_factory=lambda: object()) == 0


def test_sdlc_pedir_manda_timeout_1800_e_cancela_tarefa_em_504(monkeypatch):
    import urllib.error

    chamadas = []

    class _Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    def _urlopen(req, timeout=None):
        chamadas.append({"method": req.get_method(), "url": req.full_url, "timeout": timeout,
                         "body": json.loads(req.data) if req.data else None})
        if len(chamadas) == 1:
            raise urllib.error.HTTPError(
                req.full_url,
                504,
                "Gateway Timeout",
                {},
                io.BytesIO(json.dumps({"ok": False, "task_id": "ai_504_orfa", "error": "tempo esgotado"}).encode()),
            )
        return _Resp(json.dumps({"ok": True}).encode())

    monkeypatch.setattr(sdlc_parte.urllib.request, "urlopen", _urlopen)
    with pytest.raises(sdlc.InfraFilaErro, match="504"):
        sdlc_parte.pedir("qwen2.5-coder:7b", "PROMPT", 0.2)

    assert chamadas[0]["body"]["timeout"] == 1800
    assert chamadas[0]["timeout"] > 1800
    assert chamadas[1]["method"] == "DELETE"
    assert chamadas[1]["url"].endswith("/v1/ai/tasks/ai_504_orfa")


def test_portao_barra_prompt_vazado_e_novo_ja_existente(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "x.py").write_text("X = 1\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x_ok.py").write_text("def test_ok(): assert True\n")

    ok1, m1 = sdlc_validar.validar_card_entrada(
        {
            "arquivos": ["app/x.py"],
            "aceite": "pytest -q tests/test_x_ok.py",
            "spec": "card",
            "descricao": "texto completo do card contendo OBRIGATORIAMENTE:\n**Arquivos:** app/x.py",
        },
        tmp_path,
    )
    assert ok1 is False and "Odisseu" in m1

    ok2, m2 = sdlc_validar.validar_card_entrada(
        {
            "arquivos": ["app/x.py", "tests/test_x_ok.py"],
            "aceite": "pytest -q tests/test_x_ok.py",
            "spec": "card",
            "descricao": "**Arquivos:** app/x.py, tests/test_x_ok.py (novo)\n**Aceite:** pytest -q tests/test_x_ok.py",
        },
        tmp_path,
    )
    assert ok2 is False and "(novo)" in m2


def test_sdlc_laco_recusa_diff_vazio_e_apenas_remocao_docstring(tmp_path, monkeypatch):
    r = tmp_path / "repo"
    r.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(r)], check=True, capture_output=True)
    (r / "mod.py").write_text('"""Doc antiga."""\n\ndef ok():\n    return 1\n')
    (r / "test_mod.py").write_text("from mod import ok\n\ndef test_ok():\n    assert ok() == 1\n")
    subprocess.run(["git", "-C", str(r), "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "init"], check=True, capture_output=True)

    monkeypatch.setattr(sdlc, "RAIZ", tmp_path / "sdlc")
    monkeypatch.setattr(sdlc_laco, "_modelos_disponiveis", lambda: ["qwen2.5-coder:7b"])
    monkeypatch.setattr(sdlc_laco, "MAX_VOLTAS_TOTAL", 2)
    monkeypatch.setattr(sdlc_laco, "MAX_VOLTAS_POR_NIVEL", 2)
    monkeypatch.setattr(sdlc_laco, "TEMPERATURAS", [0.2])

    from gateway import arena_prometeu
    monkeypatch.setattr(arena_prometeu, "armas_por_nivel", lambda n, padrao=(), **_: ["qwen2.5-coder:7b"] if n == "pleno" else [])

    # 1) Resposta devolve exatamente o arquivo atual (diff vazio), mesmo com teste passando -> recusa!
    res1 = sdlc_laco.executar(
        {"key": "KAN-901", "spec": "card", "descricao": "mudar", "nivel": "pleno",
         "arquivos": ["mod.py"], "aceite": f"{Path(subprocess.__file__).parent.parent.parent / 'bin' / 'python' if False else __import__('sys').executable} -m pytest -q test_mod.py"},
        r,
        lambda *a, **k: '=== mod.py ===\n"""Doc antiga."""\n\ndef ok():\n    return 1\n=== fim ===\n',
    )
    assert res1["status"] == "falhou"
    assert "diff vazio" in res1["motivo"] and res1["log"]

    # 2) Resposta só apaga docstring -> recusa!
    res2 = sdlc_laco.executar(
        {"key": "KAN-902", "spec": "card", "descricao": "mudar", "nivel": "pleno",
         "arquivos": ["mod.py"], "aceite": f"{__import__('sys').executable} -m pytest -q test_mod.py"},
        r,
        lambda *a, **k: '=== mod.py ===\ndef ok():\n    return 1\n=== fim ===\n',
    )
    assert res2["status"] == "falhou"
    assert "docstring" in res2["motivo"]
