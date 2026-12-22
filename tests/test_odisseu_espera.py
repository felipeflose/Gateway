import json
import time

import pytest

from gateway import ai_queue, db, odisseu, odisseu_portao

MOLDE = "O QUE: x\nASSINATURA: x\nEXEMPLOS: x\nCASOS-LIMITE: x\nPASSOS: x\nNÃO FAÇA: x\n"


def _desc(arquivos):
    return f"Pedido: x\nSpec: card\nNível: 1\nArquivos: {arquivos}\nAceite: python3 -c 'import a'\n{MOLDE}"


def _issue(key, desc):
    return {"key": key, "fields": {"summary": f"Card {key}", "labels": ["demo"], "description": desc,
                                   "parent": {"key": "KAN-99"}}}


@pytest.fixture
def pasta(tmp_path):
    for a in ("a.py", "b.py", "c.py"):
        (tmp_path / a).write_text("X = 1\n")
    db.execute("INSERT INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 0, 0)",
               ("demo", json.dumps({"sdlc": {"pasta": str(tmp_path)}, "jira_epic": "KAN-99"})))
    return tmp_path


class Jira:
    def __init__(self, issues=()):
        self.issues, self.descricoes = list(issues), []

    def buscar(self, jql):
        return self.issues if jql == odisseu.JQL_ENTRADA else []

    def criar(self, *a):
        return "KAN-500"

    def atualizar_card(self, key, descricao, add_labels=()):
        self.descricoes.append(descricao)

    def comentar(self, key, texto):
        pass


class _Fila:
    """Fila de mentira: o future devolve ou levanta o que o teste mandar."""

    def __init__(self, terminou):
        self.enviados, self.cancelados, self.prazo = 0, [], None
        fila = self

        class Fut:
            def result(self, timeout=None):
                fila.prazo = timeout
                raise TimeoutError("timed out")

            def done(self):
                return terminou

        self.task = type("T", (), {"task_id": "ai_1", "priority": 2, "status": "queued", "future": Fut()})()
        self._worker = type("W", (), {"is_alive": lambda s: True})()

    def submit(self, app, **k):
        self.enviados += 1
        return self.task

    def cancel(self, task_id, reason=""):
        self.cancelados.append(task_id)


def _sem_http(monkeypatch):
    chamadas = []

    def urlopen(req, *a, **k):
        url = getattr(req, "full_url", req)
        if "/v1/ai/generate" in url:      # outras consultas (modelos instalados) não são reenvio
            chamadas.append(url)
        raise OSError("sem rede no teste")
    monkeypatch.setattr(odisseu.urllib.request, "urlopen", urlopen)
    return chamadas


def test_fila_cheia_adia_sem_mandar_o_pedido_de_novo(monkeypatch):
    fila, http = _Fila(terminou=False), _sem_http(monkeypatch)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: fila)
    r = odisseu.pedir_llm("p", "refinar KAN-1")
    assert r["ok"] is False and r["adiado"] is True
    assert (fila.enviados, fila.cancelados, http) == (1, ["ai_1"], [])
    assert fila.prazo == odisseu.ESPERA_FILA_S >= 3600


def test_prazo_estourado_pelo_modelo_continua_sendo_falha(monkeypatch):
    fila, http = _Fila(terminou=True), _sem_http(monkeypatch)
    monkeypatch.setattr(ai_queue, "get_queue", lambda: fila)
    r = odisseu.pedir_llm("p", "refinar KAN-1")
    assert r["ok"] is False and not r.get("adiado") and fila.cancelados == []
    assert r["error"] == "timed out" and http == []          # erro do modelo não vira segundo pedido (KAN-3063)


def test_card_adiado_nao_vai_para_o_n2_e_fecha_a_rodada(pasta):
    j, pedidos = Jira([_issue("KAN-1", "faz aí"), _issue("KAN-2", "faz lá")]), []

    def pedir(prompt, titulo, **k):
        pedidos.append(titulo)
        return {"ok": False, "adiado": True, "error": "fila cheia", "model": "m"}
    r = odisseu.rodar_ciclo(jira=j, pedir=pedir)
    assert [x["status"] for x in r["resultados"]] == ["adiado"] and len(pedidos) == 1
    assert db.query("SELECT * FROM odisseu_cards") == []
    assert db.query("SELECT * FROM atlas_delegacoes WHERE origem='odisseu'") == []


def test_rodada_longa_fecha_para_reler_o_jira(pasta, monkeypatch):
    monkeypatch.setattr(odisseu, "MAX_RODADA_S", 0)
    r = odisseu.rodar_ciclo(jira=Jira([_issue("KAN-1", _desc("a.py")), _issue("KAN-2", _desc("a.py"))]),
                            pedir=lambda *a, **k: time.sleep(0))
    assert len(r["resultados"]) == 1


def test_troca_do_arquivo_do_pedido_e_barrada(pasta):
    def motivo(antes, depois):
        return odisseu_portao.troca_indevida(pasta, _desc(antes), _desc(depois))
    assert "b.py" in motivo("a.py", "b.py")
    assert motivo("a.py, b.py", "b.py") == ""                    # recorte do próprio pedido
    assert motivo("a.py", "novo.py (novo), tests/test_novo.py (novo)") == ""
    assert motivo("nao_existe.py", "b.py") == ""                 # pedido errado: o Odisseu pode corrigir
    assert odisseu_portao.troca_indevida(pasta, "faz aí", _desc("b.py")) == ""
    (pasta / "gateway").mkdir()
    (pasta / "gateway/sdlc_x.py").write_text("import sys\nsys.modules[__name__] = _m\n")
    assert motivo("gateway/sdlc_x.py", "b.py") == ""             # apelido: o código mora no repo sdlc


def test_reescrita_que_troca_o_arquivo_volta_com_o_motivo(pasta):
    respostas, vistos, j = ["b.py", "a.py"], [], Jira()

    def pedir(prompt, *a, **k):
        vistos.append(prompt)
        return {"ok": True, "model": "m", "response": json.dumps(
            {"conseguiu": True, "resumo": "ok", "descricao_nova": _desc(respostas.pop(0))})}
    r = odisseu.processar_card(_issue("KAN-3", "Pedido: soma\nArquivos: a.py"), jira=j, pedir=pedir)
    assert r["status"] == "ajustado" and len(vistos) == 2
    assert "trocou o arquivo do pedido" in vistos[1]
    assert "Arquivos: a.py" in j.descricoes[0]


def test_card_tirado_da_fila_fica_quieto(pasta):
    parado = _issue("KAN-1", "faz aí")
    parado["fields"]["labels"] = ["demo", "sdlc", "fora-da-fila-20261222"]
    r = odisseu.rodar_ciclo(jira=Jira([parado]), pedir=lambda *a, **k: pytest.fail("não era para refinar"))
    assert r["resultados"] == [] and r["estado"]["pendentes_jira"] == 0


def test_regras_do_fim_do_pedido_chegam_ao_modelo(pasta):
    vistos = []

    def pedir(prompt, *a, **k):
        vistos.append(prompt)
        return {"ok": False, "adiado": True, "model": "m"}
    odisseu.processar_card(_issue("KAN-4", "Pedido: x\n" + "y" * 2500 + "\nNÃO FAÇA: mexer no KAN-2373"), jira=Jira(), pedir=pedir)
    assert "mexer no KAN-2373" in vistos[0]


def test_busca_acha_o_arquivo_pelo_assunto_e_nao_pela_ordem_alfabetica(tmp_path):
    g = tmp_path / "gateway"
    g.mkdir()
    (g / "aaa_cliente.py").write_text("def ola():\n    pass\n")
    (g / "tartaro.py").write_text("def listar_erros():\n    pass\n")
    (g / "atlas.py").write_text("def criar_delegacao():\n    'delegacoes represadas'\n")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "tartaro.py").write_text("tartaro erros")
    lista = odisseu._contexto_repo(tmp_path, "Gateway: agrupar erros do Tártaro", "").splitlines()
    assert lista[0] == "gateway/tartaro.py" and not any(".venv" in x for x in lista)
    assert odisseu._contexto_repo(tmp_path, "Gateway: tratar delegações represadas", "").startswith("gateway/atlas.py")
    assert odisseu._contexto_repo(tmp_path / "gateway" / "vazia", "x", "") == "(nenhum arquivo listado)"
