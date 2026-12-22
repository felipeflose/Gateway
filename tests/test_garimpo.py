"""Garimpo: leitura da biblioteca/tags do Ollama e a decisão fica/sai (sem rede nem modelo)."""
import json
import time

from tests.conftest import pais
from gateway import db, garimpo as g, provas_codigo as pc

TAGS = """
<a href="/library/qwen2.5-coder:latest">latest</a> <p>4.7GB</p>
<a href="/library/qwen2.5-coder:0.5b">0.5b</a> <p>398MB</p>
<a href="/library/qwen2.5-coder:7b">7b</a> <p>4.7GB</p>
<a href="/library/qwen2.5-coder:14b">14b</a> <p>9.0GB</p>
<a href="/library/qwen2.5-coder:32b">32b</a> <p>20GB</p>
<a href="/library/qwen2.5-coder:7b-instruct-q8_0">7b-instruct-q8_0</a> <p>8.1GB</p>
"""


def test_parse_tags_so_tamanhos_com_gb():
    assert g.parse_tags(TAGS, "qwen2.5-coder") == [("0.5b", 0.39), ("7b", 4.7), ("14b", 9.0), ("32b", 20.0)]
    assert g.parse_tags('<a href="/library/x:latest">l</a> 1.2GB', "x") == [("latest", 1.2)]
    assert g.TAG_TAMANHO.match("e2b") and g.TAG_TAMANHO.match("30b-a3b") and not g.TAG_TAMANHO.match("7b-q8_0")


def test_parse_biblioteca_sem_repetir():
    h = '<a href="/library/llama3.1">x</a><a href="/library/qwen2.5">y</a><a href="/library/llama3.1">z</a>'
    assert g.parse_biblioteca(h) == ["llama3.1", "qwen2.5"]


def test_codigo_vem_primeiro():
    assert g.prioridade("qwen2.5-coder", 50) < g.prioridade("llama3.1", 0)


def _nota(model, notas):
    res = {"model": model, "versao": pc.VERSAO, "notas": notas, "segundos": 10, "tarefas": []}
    pais(modelos=[model])
    db.execute("INSERT INTO provas_codigo(model, resultado, versao, medido_em) VALUES(?,?,?,?)",
               (model, json.dumps(res), pc.VERSAO, time.time()))


def test_fica_quem_e_melhor_em_alguma_qualidade():
    _nota("velho:7b", {"funcao": 1.0, "corrigir": 1.0, "ler_saida": 0.0})
    _nota("novo:8b", {"funcao": 0.0, "corrigir": 0.5, "ler_saida": 0.5})
    _nota("ruim:3b", {"funcao": 0.0, "corrigir": 0.5, "ler_saida": 0.0})
    assert "ler_saida" in g.vale_manter("novo:8b")
    assert g.vale_manter("ruim:3b") is None
    assert g.vale_manter("velho:7b")


def test_empate_nao_mantem_todos():
    """03/12/2026: 39 "mantidos" porque todos empatavam em corrigir; só o melhor (no empate, o mais rápido) fica."""
    for m, seg in [("a:1b", 5), ("b:7b", 30), ("c:9b", 60)]:
        _nota(m, {"corrigir": 1.0, "funcao": 0.0})
        db.execute("UPDATE provas_codigo SET resultado=? WHERE model=?",
                   (json.dumps({"model": m, "versao": pc.VERSAO, "notas": {"corrigir": 1.0, "funcao": 0.0},
                                "segundos": seg, "tarefas": []}), m))
    assert g.vale_manter("a:1b") and g.vale_manter("b:7b") is None and g.vale_manter("c:9b") is None


def test_nao_espera_a_fila_ficar_quieta():
    """A fila não pode parar (Felipe, 02/12): com app usando a fila o garimpo segue; só a reserva de memória segura."""
    class Q:
        reservas = []
        def _reservas_ativas(self):
            return self.reservas
    q = Q()
    assert g._livre(q) is True
    q.reservas = [{"app": "falador", "gb": 11}]
    assert g._livre(q) is False


def test_proximo_pega_o_que_cabe_e_pede_faxina(monkeypatch):
    for m, gb, pr in [("grande:14b", 9.0, 1), ("medio:7b", 4.7, 2), ("pequeno:1b", 0.8, 3)]:
        pais(modelos=[m])
        db.execute("INSERT INTO garimpo(model, nome, tamanho_gb, prioridade, status) VALUES(?,?,?,?,'novo')",
                   (m, m.split(':')[0], gb, pr))
    livre = {"gb": 26.5}
    monkeypatch.setattr(g.disco, "livre_gb", lambda: livre["gb"])
    pedidos = []
    monkeypatch.setattr(g.disco, "garantir", lambda alvo, q=None, **k: pedidos.append((alvo, k)) or {"ok": False})
    assert g._proximo() == "medio:7b"            # o grande (9 GB) não cabe em 26,5 GB; o médio cabe e passa na frente
    livre["gb"] = 15.0
    g._ultima_faxina = 0
    assert g._proximo() == ""                    # nada cabe: pede a faxina (pode apagar modelo parado sem pin) e espera
    assert pedidos and pedidos[0][1]["pode_apagar_modelo"] is True and pedidos[0][0] == g.precisa_gb(0.8)  # autorizado pelo Felipe (02/12)


class _FilaFalsa:
    def __init__(self, vazia=True):
        import threading
        self._lock = threading.RLock()
        self._active = None if vazia else object()
        self._heap = []
        self.puxados = []

    def _reservas_ativas(self):
        return []

    def pull(self, m):
        self.puxados.append(m)
        return True, ""


def test_baixa_adiantado_um_so_e_depois_avalia_ele(monkeypatch):
    for m, gb, pr in [("a:7b", 4.7, 1), ("b:7b", 4.7, 2)]:
        pais(modelos=[m])
        db.execute("INSERT INTO garimpo(model, nome, tamanho_gb, prioridade, status) VALUES(?,?,?,?,'novo')", (m, m[0], gb, pr))
    monkeypatch.setattr(g.disco, "livre_gb", lambda: 100.0)
    q = _FilaFalsa(vazia=True)
    assert g._baixar_adiantado(q) == "a:7b" and q.puxados == ["a:7b"]
    assert g._baixar_adiantado(q) is None           # já tem um baixado esperando: não baixa outro
    assert g._proximo(q) == "a:7b"                  # o baixado é o próximo a ser avaliado
    assert g._baixar_adiantado(_FilaFalsa(vazia=False)) is None   # fila de IA ocupada agora: não baixa
