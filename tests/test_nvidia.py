"""NVIDIA direto pela API (sem opencode): chave só no cabeçalho, JSON, erros claros e a oficina travada.
Nenhum teste chama a NVIDIA de verdade."""
import json
import subprocess

import httpx
import pytest

from gateway import nvidia


class _Resp:
    def __init__(self, code, corpo):
        self.status_code, self._c = code, corpo
        self.text = json.dumps(corpo)

    def json(self):
        return self._c


def _msg(conteudo=None, tool_calls=None, fim="stop"):
    return _Resp(200, {"choices": [{"message": {"content": conteudo, "tool_calls": tool_calls}, "finish_reason": fim}]})


@pytest.fixture
def http(monkeypatch):
    """Finge a NVIDIA: cada chamada devolve a próxima resposta da lista."""
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-teste")
    vistos, fila = [], []
    def post(url, json=None, timeout=None, headers=None):
        vistos.append({"url": url, "body": json, "headers": headers, "timeout": timeout})
        r = fila.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(nvidia.httpx, "post", post)
    return vistos, fila


def test_pedir_json_direto_pela_api_com_a_chave_so_no_cabecalho(http):
    vistos, fila = http
    fila.append(_msg('Aqui: {"causa": "c", "regra": "r"}'))
    out = nvidia.pedir_json("por quê?", {"type": "object", "required": ["causa", "regra"]})
    assert out == {"causa": "c", "regra": "r"}
    v = vistos[0]
    assert v["url"] == nvidia.URL and v["body"]["model"] == "moonshotai/kimi-k3.1-pro"
    assert v["headers"]["Authorization"] == "Bearer nvapi-teste"
    assert "nvapi-teste" not in json.dumps(v["body"]), "a chave nunca vai no corpo"
    assert "tools" not in v["body"], "os curadores não usam ferramenta nenhuma"


@pytest.mark.parametrize("resp,trecho", [
    (_msg("não sei"), "sem JSON"),
    (_msg('{"causa": "c"}'), "sem os campos"),
    (_Resp(429, {"detail": "rate limit"}), "HTTP 429"),
    (_msg(None, fim="length"), "vazio"),
    (httpx.ReadTimeout("x"), "não respondeu"),
    (httpx.ConnectError("x"), "fora do ar"),
])
def test_erros_claros(http, resp, trecho):
    http[1].append(resp)
    with pytest.raises(nvidia.NvidiaErro, match=trecho):
        nvidia.pedir_json("x", {"type": "object", "required": ["causa", "regra"]})


def test_sem_chave_avisa(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "")
    with pytest.raises(nvidia.NvidiaErro, match="sem NVIDIA_API_KEY"):
        nvidia.pedir_json("x", {})


def test_nao_espera_para_sempre(http):
    """A NVIDIA às vezes recebe o pedido e nunca responde: a espera tem limite."""
    http[1].append(_msg('{"a": 1}'))
    nvidia.pedir_json("x", {}, timeout_s=9999)
    assert http[0][0]["timeout"].read == nvidia.ESPERA_S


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
