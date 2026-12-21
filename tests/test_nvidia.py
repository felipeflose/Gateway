"""NVIDIA para o Hércules e o Asclépio, SEMPRE pela fila de IA (pista expressa): lastro no banco, auditoria,
Tártaro; e a oficina travada. Nenhum teste chama a NVIDIA de verdade (conftest bloqueia)."""
import json
import subprocess
import types

import httpx
import pytest

from gateway import ai_queue, db, nvidia
from tests.conftest import pais
from tests.test_nvidia_api import FakeNuvem
from tests.test_ai_queue import make_queue


@pytest.fixture
def fila(monkeypatch):
    """A fila deste processo (o Gateway dos testes), com uma NVIDIA falsa."""
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-teste")
    pais(apps=("admin",))
    fake = FakeNuvem()
    q = make_queue(fake, start=False)                     # o worker local nem liga: a pista expressa não depende dele
    monkeypatch.setattr(ai_queue, "_queue", q)
    assert ai_queue._trava_fd is not None
    return fake


def test_pedir_json_vai_pela_fila_com_lastro(fila):
    fila.resposta = 'Aqui: {"causa": "c", "regra": "r"}'
    out = nvidia.pedir_json("por quê?", {"type": "object", "required": ["causa", "regra"]}, quem="asclepio")
    assert out == {"causa": "c", "regra": "r"}
    auth, body = fila.nuvem[0]
    assert auth == "Bearer nvapi-teste" and body["model"] == "moonshotai/kimi-k3.1-pro"
    assert "nvapi-teste" not in json.dumps(body) and "tools" not in body
    t = db.one("SELECT * FROM ai_tasks WHERE model=?", (nvidia.MODELO,))
    assert t["status"] == "completed" and t["priority"] == 0 and t["category"] == "asclepio"
    assert json.loads(db.one("SELECT result FROM ai_task_io WHERE task_id=?", (t["task_id"],))["result"])["message"]
    assert db.one("SELECT COUNT(*) n FROM audit_events WHERE ref=? AND action='executed'", (t["task_id"],))["n"] == 1


@pytest.mark.parametrize("resposta,status,trecho", [
    ("não sei", 200, "sem JSON"),
    ('{"causa": "c"}', 200, "sem os campos"),
    ("x", 429, "429"),
])
def test_erros_claros(fila, resposta, status, trecho):
    fila.resposta, fila.status = resposta, status
    with pytest.raises(nvidia.NvidiaErro, match=trecho):
        nvidia.pedir_json("x", {"type": "object", "required": ["causa", "regra"]})


def test_falha_da_nvidia_vai_ao_tartaro_pela_fila(fila):
    fila.status = 500
    with pytest.raises(nvidia.NvidiaErro, match="pela fila"):
        nvidia.conversar([{"role": "user", "content": "x"}], quem="hercules")
    e = db.one("SELECT origem, agente, modelo FROM tartaro_erros WHERE modelo=?", (nvidia.MODELO,))
    assert e and e["origem"] == "ai_queue" and e["agente"] == "hercules"


def test_ferramentas_vao_e_voltam_pela_fila(fila, monkeypatch):
    pedido = [{"id": "c1", "type": "function", "function": {"name": "ler", "arguments": '{"arquivo": "a.py"}'}}]
    orig = FakeNuvem.__call__
    def com_ferramenta(self, req):
        if req.url.host == httpx.URL(nvidia.nvidia_api.URL).host:
            self.nuvem.append((req.headers.get("authorization"), json.loads(req.content)))
            return httpx.Response(200, json={"choices": [{"message": {"content": None, "tool_calls": pedido},
                                                          "finish_reason": "tool_calls"}]})
        return orig(self, req)
    monkeypatch.setattr(FakeNuvem, "__call__", com_ferramenta)
    hist = [{"role": "user", "content": "leia"},
            {"role": "assistant", "content": "", "tool_calls": pedido},
            {"role": "tool", "tool_call_id": "c1", "content": "x = 1"}]
    msg = nvidia.conversar(hist, ferramentas=nvidia.FERRAMENTAS, quem="hercules")
    assert msg["tool_calls"] == pedido
    body = fila.nuvem[0][1]
    assert body["tools"] == nvidia.FERRAMENTAS
    assert body["messages"][1]["tool_calls"] == pedido and body["messages"][2]["tool_call_id"] == "c1"


def test_fora_do_gateway_pede_pelo_http_da_fila(monkeypatch):
    """O Hércules e o Asclépio rodam pelo launchd: pedem à fila do Gateway pelo HTTP, com o token de admin."""
    monkeypatch.setattr(ai_queue, "_trava_fd", None)
    vistos = []
    def post(url, json=None, timeout=None, headers=None):
        vistos.append({"url": url, "body": json, "headers": headers})
        return types.SimpleNamespace(status_code=200, json=lambda: {"ok": True, "message": {"content": '{"a": 1}'}})
    monkeypatch.setattr(nvidia.httpx, "post", post)
    assert nvidia.pedir_json("x", {}, quem="asclepio") == {"a": 1}
    v = vistos[0]
    assert v["url"].endswith("/v1/ai/chat") and v["headers"]["Authorization"] == "Bearer admin-test"
    assert v["body"]["caller"] == "asclepio" and v["body"]["model"] == nvidia.MODELO
    monkeypatch.setattr(nvidia, "ESPERA_GW_S", 0)
    def caiu(*a, **k):
        raise httpx.ConnectError("x")
    monkeypatch.setattr(nvidia.httpx, "post", caiu)
    with pytest.raises(nvidia.GatewayForaErro, match="Gateway fora do ar"):
        nvidia.pedir_json("x", {})


def test_pela_fila_espera_gateway_reiniciar_e_nao_retenta_read_timeout(monkeypatch):
    """Reinício do Gateway derruba a conexão ou dá Connection refused por alguns segundos: espera voltar."""
    monkeypatch.setattr(ai_queue, "_trava_fd", None)
    monkeypatch.setattr(nvidia, "ESPERA_GW_S", 10)
    dormiu = []
    monkeypatch.setattr(nvidia.time, "sleep", lambda s: dormiu.append(s))
    tentativas = [
        httpx.RemoteProtocolError("Server disconnected without sending a response."),
        httpx.ConnectError("[Errno 61] Connection refused"),
        types.SimpleNamespace(status_code=200, json=lambda: {"ok": True, "message": {"content": '{"ok": 1}'}}),
    ]
    chamadas = []
    def post(*a, **k):
        chamadas.append(1)
        x = tentativas.pop(0)
        if isinstance(x, Exception):
            raise x
        return x
    monkeypatch.setattr(nvidia.httpx, "post", post)
    assert nvidia.pedir_json("x", {}, quem="hercules") == {"ok": 1}
    assert len(chamadas) == 3 and len(dormiu) == 2

    chamadas.clear()
    dormiu.clear()
    def post_timeout(*a, **k):
        chamadas.append(1)
        raise httpx.ReadTimeout("fim")
    monkeypatch.setattr(nvidia.httpx, "post", post_timeout)
    with pytest.raises(nvidia.NvidiaErro, match="não respondeu em"):
        nvidia.pedir_json("x", {}, quem="hercules")
    assert len(chamadas) == 1 and not dormiu


def test_pela_fila_reinicia_janela_apos_conexao_estabelecida_em_segundo_reinicio(monkeypatch):
    """Se conectou no Gateway e ficou em voo (>=5 s) antes de cair em novo reinício, renova a janela de espera."""
    monkeypatch.setattr(ai_queue, "_trava_fd", None)
    monkeypatch.setattr(nvidia, "ESPERA_GW_S", 10)
    relogio = [0.0]
    monkeypatch.setattr(nvidia.time, "monotonic", lambda: relogio[0])
    monkeypatch.setattr(nvidia.time, "sleep", lambda s: relogio.__setitem__(0, relogio[0] + s))

    passos = iter([
        (0.1, httpx.ConnectError("[Errno 61] Connection refused")),
        (15.0, httpx.RemoteProtocolError("Server disconnected without sending a response.")),
        (1.0, types.SimpleNamespace(status_code=200, json=lambda: {"ok": True, "message": {"content": '{"ok": 2}'}})),
    ])
    chamadas = []

    def post(*a, **k):
        chamadas.append(relogio[0])
        dur, res = next(passos)
        relogio[0] += dur
        if isinstance(res, Exception):
            raise res
        return res

    monkeypatch.setattr(nvidia.httpx, "post", post)
    assert nvidia.pedir_json("x", {}, quem="hercules") == {"ok": 2}
    assert len(chamadas) == 3

    relogio[0] = 0.0
    def sempre_cai(*a, **k):
        relogio[0] += 0.5
        raise httpx.RemoteProtocolError("Server disconnected without sending a response.")

    monkeypatch.setattr(nvidia.httpx, "post", sempre_cai)
    with pytest.raises(nvidia.GatewayForaErro, match="Server disconnected"):
        nvidia.pedir_json("x", {}, quem="hercules")
    assert relogio[0] >= 10.0


@pytest.fixture
def copia(tmp_path):
    r = tmp_path / "copia"
    (r / "gateway").mkdir(parents=True)
    (r / "tests").mkdir()
    (r / "data").mkdir()
    (r / "gateway" / "fila.py").write_text("def limite():\n    return 1\n")
    (r / "data" / "segredo.txt").write_text("x")
    (r / ".env").write_text("NVIDIA_API_KEY=segredo\n")
    (tmp_path / "fora.txt").write_text("fora")
    subprocess.run(["git", "init", "-q"], cwd=r, check=True)
    return nvidia.Oficina(r, permitidos=("gateway/", "tests/"), proibidos=(".env", "data/", ".git"), python=__import__("sys").executable)


@pytest.mark.parametrize("nome,args", [
    ("ler", {"arquivo": ".env"}),
    ("ler", {"arquivo": "data/segredo.txt"}),
    ("ler", {"arquivo": "../fora.txt"}),
    ("ler", {"arquivo": "/etc/passwd"}),
    ("ler", {"arquivo": ".git/config"}),
    ("listar", {"pasta": "data"}),
    ("escrever", {"arquivo": "launchd/x.plist", "conteudo": "x"}),
    ("escrever", {"arquivo": ".env", "conteudo": "x"}),
    ("trocar", {"arquivo": "../fora.txt", "velho": "fora", "novo": "dentro"}),
    ("testar", {"arquivo": "gateway/fila.py"}),
    ("apagar", {"arquivo": "gateway/fila.py"}),
])
def test_oficina_travada(copia, nome, args):
    assert copia.executar(nome, args).startswith("ERRO")
    assert (copia.raiz.parent / "fora.txt").read_text() == "fora"


def test_procurar_nao_mostra_o_proibido(copia):
    (copia.raiz / "data" / "x.py").write_text("SEGREDO = 1\n")
    (copia.raiz / "gateway" / "y.py").write_text("SEGREDO = 2\n")
    out = copia.executar("procurar", {"padrao": "SEGREDO"})
    assert "gateway/y.py" in out and "data/" not in out


def test_agente_le_troca_testa_e_responde(copia):
    """O modelo pede ferramentas, o Gateway executa na cópia, e ele termina com o JSON."""
    (copia.raiz / "tests" / "test_fila.py").write_text(
        "import sys; sys.path.insert(0, '.')\nfrom gateway.fila import limite\ndef test_x():\n    assert limite() == 2\n")
    passos = [
        [{"id": "1", "function": {"name": "ler", "arguments": json.dumps({"arquivo": "gateway/fila.py"})}}],
        [{"id": "2", "function": {"name": "trocar", "arguments": json.dumps(
            {"arquivo": "gateway/fila.py", "velho": "return 1", "novo": "return 2"})}}],
        [{"id": "3", "function": {"name": "testar", "arguments": json.dumps({"arquivo": "tests/test_fila.py"})}}],
        None,
    ]
    conversa = []
    def chamar(msgs, **k):
        conversa.append([dict(m) for m in msgs])
        tc = passos.pop(0)
        return {"content": None, "tool_calls": tc} if tc else {"content": '{"causa": "limite errado"}'}
    out = nvidia.trabalhar(copia, "conserte", chamar=chamar)
    assert out == '{"causa": "limite errado"}'
    assert (copia.raiz / "gateway" / "fila.py").read_text().endswith("return 2\n")
    respostas = [m["content"] for m in conversa[-1] if m["role"] == "tool"]
    assert "1\tdef limite():" in respostas[0] and respostas[1] == "ok" and "1 passed" in respostas[2]


def test_agente_tem_limite_de_passos(copia):
    sempre = lambda msgs, **k: {"tool_calls": [{"id": "x", "function": {"name": "diff", "arguments": "{}"}}]}
    with pytest.raises(nvidia.NvidiaErro, match="passos"):
        nvidia.trabalhar(copia, "x", chamar=sempre, max_passos=3)


def test_modelo_e_avisado_quando_os_passos_acabam(copia):
    vistos = []
    def chamar(msgs, **k):
        vistos.append(msgs[-1]["content"])
        return {"tool_calls": [{"id": "x", "function": {"name": "diff", "arguments": "{}"}}]}
    with pytest.raises(nvidia.NvidiaErro, match="passos"):
        nvidia.trabalhar(copia, "x", chamar=chamar, max_passos=10)
    assert any("Restam 8 passos" in str(v) for v in vistos)


def test_ler_aceita_faixa_de_linhas_e_avisa_corte(copia):
    (copia.raiz / "gateway" / "grande.py").write_text("\n".join(f"linha_{i} = {i}" for i in range(1, 1000)))
    trecho = copia.executar("ler", {"arquivo": "gateway/grande.py", "inicio": "250", "fim": "253"})
    assert "250\tlinha_250 = 250" in trecho and "253\tlinha_253 = 253" in trecho and "249\t" not in trecho
    cortado = copia.executar("ler", {"arquivo": "gateway/grande.py"})
    assert "cortado na linha" in cortado and "de 999; use ler com inicio=" in cortado
