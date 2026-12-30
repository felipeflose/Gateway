import json

import pytest
from fastapi.testclient import TestClient

from gateway import jira, registry
from tests.conftest import manifest


def _app(**jira_cfg):
    m = manifest()
    if jira_cfg:
        m["jira"] = {"project": "KAN", **jira_cfg}
    registry.register(m)
    return registry.get("demo")


CARDS = [
    {"ref": "E1", "tipo": "Epic", "summary": "Novidade X", "description": "d", "parent": None, "labels": []},
    {"ref": None, "tipo": "Tarefa", "summary": "Oportunidade: X", "description": "épico {E1}", "parent": "KAN-24"},
    {"ref": None, "tipo": "Tarefa", "summary": "Fazer X", "description": "", "parent": "{E1}"},
]


def test_sem_jira_no_manifesto_recusa():
    with pytest.raises(jira.JiraError) as e:
        jira.validar(_app(), CARDS)
    assert e.value.status == 403


def test_parent_fora_do_manifesto_e_epico_sem_permissao():
    a = _app(parents=["KAN-1"], create_epics=True)
    with pytest.raises(jira.JiraError, match="fora de jira.parents"):
        jira.validar(a, CARDS)
    registry._invalidate()
    a = _app(parents=["KAN-24"], create_epics=False)
    with pytest.raises(jira.JiraError, match="épicos"):
        jira.validar(a, CARDS)


def test_ref_precisa_vir_antes():
    a = _app(parents=["KAN-24"], create_epics=True)
    with pytest.raises(jira.JiraError, match="ref"):
        jira.validar(a, [CARDS[2], CARDS[0]])


def test_cria_pelo_token_e_audita(monkeypatch):
    a = _app(parents=["KAN-24"], create_epics=True)
    chamado = {}

    def falso(projeto, cards):
        chamado.update(projeto=projeto, cards=cards)
        return ["KAN-100", "KAN-101", "KAN-102"], {"turnos": 3}

    monkeypatch.setattr(jira, "_via_token", falso)
    monkeypatch.setenv("GATEWAY_JIRA_VIA", "token")
    out = jira.criar(a, json.loads(json.dumps(CARDS)))
    assert out["chaves"] == ["KAN-100", "KAN-101", "KAN-102"] and out["via"] == "token"
    assert chamado["projeto"] == "KAN" and all("demo" in c["labels"] for c in chamado["cards"])


def test_desligado_devolve_503(monkeypatch):
    a = _app(parents=["KAN-24"], create_epics=True)
    monkeypatch.setenv("GATEWAY_JIRA_VIA", "desligado")
    with pytest.raises(jira.JiraError) as e:
        jira.criar(a, json.loads(json.dumps(CARDS)))
    assert e.value.status == 503


def test_rota_http_com_idempotencia(monkeypatch):
    from gateway import main
    m = manifest()
    m["jira"] = {"project": "KAN", "parents": ["KAN-24"], "create_epics": True}
    _, token = registry.register(m)
    n = {"c": 0}

    def falso(projeto, cards):
        n["c"] += 1
        return [f"KAN-{200 + i}" for i in range(len(cards))], {}

    monkeypatch.setattr(jira, "_via_token", falso)
    monkeypatch.setenv("GATEWAY_JIRA_VIA", "token")
    c = TestClient(main.app)
    h = {"Authorization": f"Bearer {token}"}
    r1 = c.post("/v1/jira/issues", json={"cards": CARDS, "client_ref": "job1"}, headers=h)
    r2 = c.post("/v1/jira/issues", json={"cards": CARDS, "client_ref": "job1"}, headers=h)
    assert r1.status_code == 200 and r1.json()["chaves"] == ["KAN-200", "KAN-201", "KAN-202"]
    assert r2.json()["duplicate"] is True and n["c"] == 1


def test_status_invalido_recusado():
    a = _app(parents=["KAN-24"], create_epics=True)
    with pytest.raises(jira.JiraError, match="status"):
        jira.validar(a, [{"tipo": "Tarefa", "summary": "x", "parent": "KAN-24", "status": "Feito"}])
    jira.validar(a, [{"tipo": "Tarefa", "summary": "x", "parent": "KAN-24", "status": "Concluído"}])


def test_fontes_lista_epicos_das_apps_ativas():
    from gateway import main
    m = manifest()
    m["jira_epic"] = "KAN-122"
    m["jira"] = {"project": "KAN", "parents": ["KAN-122"]}
    _, token = registry.register(m)
    inv = manifest()
    inv["name"] = "investigador"
    inv["jira_epic"] = "KAN-24"
    registry.register(inv)
    c = TestClient(main.app)
    assert c.get("/v1/jira/fontes").status_code == 401
    d = c.get("/v1/jira/fontes", headers={"Authorization": f"Bearer {token}"}).json()
    assert d["eu"]["jira_epic"] == "KAN-122" and d["eu"]["parents"] == ["KAN-122"]
    assert {"app": "investigador", "jira_epic": "KAN-24", "project": None, "parents": []} in d["apps"]


def test_reenvio_depois_de_queda_nao_duplica(monkeypatch):
    """KAN-220: o Gateway caiu no meio de um pedido e só parte dos cards foi criada; reenviar duplicava."""
    import requests
    monkeypatch.setenv("GATEWAY_JIRA_EMAIL", "robo@exemplo.invalid")
    monkeypatch.setenv("GATEWAY_JIRA_TOKEN", "x")
    existentes = {"Novidade X": "KAN-300"}          # o épico já tinha sido criado antes da queda
    criados = []

    class R:
        def __init__(self, code, data):
            self.status_code, self._d, self.text = code, data, json.dumps(data)

        def json(self):
            return self._d

    def get(url, params=None, **k):
        if url.endswith("/search"):
            achados = [{"key": v, "fields": {"summary": s}} for s, v in existentes.items() if s in params["jql"]]
            return R(200, {"issues": achados})
        return R(200, {"transitions": []})

    def post(url, json=None, **k):
        chave = f"KAN-{301 + len(criados)}"
        criados.append((json["fields"]["summary"], (json["fields"].get("parent") or {}).get("key")))
        existentes[json["fields"]["summary"]] = chave
        return R(201, {"key": chave})

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "post", post)
    chaves, _ = jira._via_token("KAN", json.loads(json.dumps(CARDS)))
    assert chaves == ["KAN-300", "KAN-301", "KAN-302"]
    assert criados == [("Oportunidade: X", "KAN-24"), ("Fazer X", "KAN-300")]   # o filho aponta para o épico que já existia
    chaves2, _ = jira._via_token("KAN", json.loads(json.dumps(CARDS)))
    assert chaves2 == chaves and len(criados) == 2                                  # reenviar de novo não cria nada


def test_prompt_do_claude_manda_procurar_antes_de_criar():
    p = jira.PROMPT.format(site="s", projeto="KAN", cards="[]")
    assert "ANTES de criar" in p and "{ref}" in p and "{E1}" in p


def test_ocioso_conta_pedido_de_jira_em_andamento(monkeypatch):
    from gateway import ai_queue, main
    monkeypatch.setattr(ai_queue, "_queue", ai_queue.AIQueue(ollama_url="http://x", start_worker=False))
    c = TestClient(main.app)
    h = {"Authorization": "Bearer admin-test"}
    assert c.get("/v1/admin/ocioso", headers=h).json() == {"ocioso": True, "motivos": []}
    with jira._lock:
        r = c.get("/v1/admin/ocioso", headers=h).json()
    assert r["ocioso"] is False and "Jira" in r["motivos"][0]
    assert c.get("/v1/admin/ocioso").status_code == 401


def test_cota_do_claude_esgotada_vira_503_para_reenviar_depois(monkeypatch):
    import subprocess

    class R:
        returncode = 1
        stderr = ""
        stdout = json.dumps({"is_error": True, "result": "You've hit your session limit · resets 2pm"})

    monkeypatch.setattr(jira, "_claude_bin", lambda: "/bin/true")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: R())
    with pytest.raises(jira.JiraError) as e:
        jira._via_claude("KAN", json.loads(json.dumps(CARDS)))
    assert e.value.status == 503 and "reenvie" in str(e.value)


def test_o_claude_nao_cria_mais_card(monkeypatch):
    a = _app(parents=["KAN-24"], create_epics=True)
    monkeypatch.setenv("GATEWAY_JIRA_VIA", "claude")
    with pytest.raises(jira.JiraError) as e:
        jira.criar(a, json.loads(json.dumps(CARDS)))
    assert e.value.status == 503
