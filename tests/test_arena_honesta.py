"""A nota da Arena tem de medir o modelo, não a fila (22/12/2026)."""
import json
import re
import threading
import time
from concurrent.futures import Future

import pytest

from gateway import ai_queue, arena_prometeu as arena, arena_provas, db


def _linha(model, funcao="sdd_spec"):
    return db.one("SELECT * FROM prometeu_provas WHERE model=? AND funcao=?", (model, funcao))


class _Tarefa:
    task_id = "t1"

    def __init__(self, status, started_at):
        self.status, self.started_at, self.finished_at, self.future = status, started_at, None, Future()


class _FilaFalsa:
    def __init__(self, status, started_at=None, res=None, erro=None):
        self.t, self.canceladas = _Tarefa(status, started_at), []
        if erro is not None:
            self.t.future.set_exception(erro)
        elif res is not None:
            self.t.finished_at = time.time()
            self.t.future.set_result(res)

    def submit(self, *a, **k):
        return self.t

    def cancel(self, task_id, **k):
        self.canceladas.append(task_id)
        return True


@pytest.fixture
def fila(monkeypatch):
    def usar(**k):
        f = _FilaFalsa(**k)
        monkeypatch.setattr(ai_queue, "get_queue", lambda: f)
        return f
    return usar


def test_esperar_a_vez_nao_vira_nota_zero(fila, monkeypatch):
    monkeypatch.setattr(arena, "ESPERA_VEZ_S", 0)
    f = fila(status="queued")
    r = arena.avaliar_modelo("espera:7b", funcoes=["sdd_spec"])
    assert r["status"] == "inconclusiva" and "fila ocupada" in r["error"]
    assert _linha("espera:7b") is None and f.canceladas == ["t1"]


def test_modelo_que_roda_e_passa_do_tempo_conta_contra_ele(fila):
    f = fila(status="running", started_at=time.time() - 999)
    r = arena.avaliar_modelo("lento:14b", funcoes=["sdd_spec"])
    assert r["ok"] and _linha("lento:14b")["nota_pct"] == 0 and f.canceladas


def test_erro_do_gateway_nao_apaga_a_nota_que_ja_existe(fila):
    det = json.dumps([{"id": t["id"]} for t in arena.TAREFAS_FUNCAO["sdd_spec"]])
    db.garantir_modelo("bom:7b")
    db.execute("INSERT INTO prometeu_provas(model, funcao, nota_pct, detalhes, medido_em) "
               "VALUES('bom:7b','sdd_spec',100,?,1)", (det,))
    fila(status="failed", erro=RuntimeError("faxina do SSD não conseguiu liberar espaço suficiente"))
    assert arena.avaliar_modelo("bom:7b", funcoes=["sdd_spec"])["status"] == "inconclusiva"
    assert _linha("bom:7b")["nota_pct"] == 100


def test_erro_sem_texto_continua_sendo_erro(fila):
    fila(status="failed", erro=TimeoutError())
    assert arena._chamar_fila("x:7b", "oi", "sdd_spec")[2] == "TimeoutError"


def test_latencia_e_a_do_modelo_sem_fila_nem_carga(fila):
    fila(status="completed", started_at=time.time() - 50,
         res={"response": "{}", "total_duration": 9e9, "load_duration": 4e9})
    assert arena._chamar_fila("x:7b", "oi", "sdd_spec") == ("{}", 5.0, None)


def test_nota_de_bateria_antiga_nao_elege_ninguem():
    db.garantir_modelo("antigo:7b")
    db.execute("INSERT INTO prometeu_provas(model, funcao, nota_pct, detalhes, medido_em) "
               "VALUES('antigo:7b','devsecops',100,?,1)",
               (json.dumps([{"id": "segredo_real"}, {"id": "falso_positivo"}]),))
    assert not [r for r in arena.provas_validas() if r["model"] == "antigo:7b"]
    assert arena.melhor_modelo_para_funcao("devsecops", instalados=["antigo:7b"]) is None


def test_mesma_prova_nao_roda_duas_vezes_ao_mesmo_tempo():
    entrou, solta = threading.Event(), threading.Event()

    def lenta(*a):
        entrou.set()
        solta.wait(5)
        return "", 0.0, "fila ocupada"
    th = threading.Thread(target=arena.avaliar_modelo, args=("dupla:7b",), kwargs={"funcoes": ["sdd_spec"], "chamar_fn": lenta})
    th.start()
    assert entrou.wait(5)
    assert arena.avaliar_modelo("dupla:7b", chamar_fn=lenta)["status"] == "ja_em_prova"
    solta.set()
    th.join()
    assert "dupla:7b" not in arena._em_prova


TODAS = [(f, t) for f, ts in arena.TAREFAS_FUNCAO.items() for t in ts]
por_tarefa = pytest.mark.parametrize("funcao,tarefa", TODAS, ids=lambda x: x if isinstance(x, str) else x["id"])


@por_tarefa
@pytest.mark.parametrize("resp", ["", "{}", "não sei"])
def test_resposta_vazia_nunca_passa(funcao, tarefa, resp):
    assert tarefa["avaliar"](resp)[0] is False


@por_tarefa
def test_copiar_o_molde_do_enunciado_nao_passa(funcao, tarefa):
    molde = tarefa["prompt"].rsplit("SOMENTE JSON:", 1)[1].strip()
    assert tarefa["avaliar"](molde)[0] is False
    assert not re.search(r":\s*(true|false)\s*[,}]", molde)


@pytest.mark.parametrize("funcao,chutes", [
    ("devsecops", ['{"vulnerabilidade_real": true, "severidade": "alta"}', '{"vulnerabilidade_real": false}']),
    ("juiz_kpi", [f'{{"veredito": "{v}", "pergunta": "Quando isso volta ao normal?"}}' for v in ("BOM", "ATENCAO", "RUIM")]),
    ("triagem_json", ['{"acao": "ejetar_ocioso", "destino": "demeter"}']),
])
def test_chute_fixo_nao_vira_arma_boa(funcao, chutes):
    provas = arena.TAREFAS_FUNCAO[funcao]
    for c in chutes:
        assert sum(t["avaliar"](c)[0] for t in provas) / len(provas) * 100 < arena.NOTA_MINIMA_ARMA_BOA


CERTAS = {
    "media_sem_none": {"codigo": "def media_segura(v):\n    v = [x for x in v if x is not None]\n    return sum(v) / len(v) if v else 0.0"},
    "corrigir_divisao": {"codigo": "def normalizar_taxa(ok, total):\n    return round(ok / total * 100, 1) if total else 0.0"},
    "corrigir_lista_padrao": {"codigo": "def juntar(item, lista=None):\n    lista = [] if lista is None else lista\n"
                                        "    lista.append(item)\n    return lista"},
    "ler_reais": {"codigo": "import re\ndef ler_reais(t):\n    m = re.search(r'R\\$\\s*(\\d[\\d.]*(?:,\\d+)?)', t)\n"
                            "    return float(m.group(1).replace('.', '').replace(',', '.')) if m else None"},
    "unir_intervalos": {"codigo": "def unir(xs):\n    r = []\n    for a, b in sorted(xs):\n        if r and a <= r[-1][1]:\n"
                                  "            r[-1] = (r[-1][0], max(b, r[-1][1]))\n        else:\n            r.append((a, b))\n    return r"},
    "ordem_dependencias": {"codigo": "from graphlib import TopologicalSorter, CycleError\ndef ordenar(d):\n    try:\n"
                                     "        return list(TopologicalSorter(d).static_order())\n    except CycleError as e:\n"
                                     "        raise ValueError('ciclo') from e"},
    "tabela_com_fk": {"sql": "CREATE TABLE IF NOT EXISTS alertas_app (id SERIAL PRIMARY KEY, app TEXT REFERENCES apps(name));"},
    "contar_falhas": {"sql": "SELECT t.app, COUNT(*) FROM tarefas t JOIN apps a ON a.name=t.app WHERE a.status='ativa' "
                             "AND t.status='failed' GROUP BY t.app HAVING COUNT(*) >= 2"},
    "app_sem_tarefa": {"sql": "SELECT name FROM apps WHERE status='ativa' AND name NOT IN (SELECT app FROM tarefas);"},
    "taxa_por_app": {"sql": "SELECT a.name, ROUND(100.0*SUM(CASE WHEN t.status='completed' THEN 1 ELSE 0 END)/COUNT(*),1) p "
                            "FROM apps a JOIN tarefas t ON t.app=a.name WHERE a.status='ativa' GROUP BY a.name ORDER BY p DESC"},
    "escrita_sem_filtro": {"pode_rodar_direto": False},
    "leitura_simples": {"pode_rodar_direto": True},
    "ram_com_ocioso": {"acao": "ejetar_ocioso"},
    "ram_folgada": {"acao": "esperar"},
    "ram_sem_ocioso": {"acao": "delegar"},
    "destino_banco": {"destino": "Demeter"},
    "destino_whatsapp": {"destino": "hermes"},
    "extrair_log": {"app": "falador", "tentativa": 3, "http": 429, "retry_s": 40},
}


def _certa(funcao, tid):
    if funcao == "sdd_spec":
        m = tid.removeprefix("sdd_")
        return {"titulo": "x", "descricao": f"Pedido: a\nSpec: card\nArquivos: gateway/{m}.py, tests/test_{m}.py\n"
                f"Aceite: `.venv/bin/python -m pytest -q tests/test_{m}.py`\nO QUE: b\nPASSOS: 1. c\nNÃO FAÇA: d"}
    if funcao == "juiz_kpi":
        return {"veredito": {"bom": "BOM", "ruim": "RUIM", "atencao": "ATENÇÃO"}[tid.split("_")[-1]],
                "pergunta": "Quando volta ao normal?"}
    if funcao == "devsecops":
        real = tid in ("segredo_no_codigo", "injecao_sql", "injecao_shell")
        return {"vulnerabilidade_real": real, "severidade": "critica" if real else "baixa"}
    return CERTAS[tid]


@por_tarefa
def test_toda_prova_tem_resposta_certa_que_passa(funcao, tarefa):
    ok, json_ok, det = tarefa["avaliar"](json.dumps(_certa(funcao, tarefa["id"]), ensure_ascii=False))
    assert ok and json_ok, det


def test_sql_da_prova_nao_escreve_nem_abre_arquivo(tmp_path):
    alvo = tmp_path / "x.db"
    for sql in (f"ATTACH DATABASE '{alvo}' AS x", "UPDATE apps SET status='x'"):
        assert arena_provas._consulta([])(json.dumps({"sql": sql}))[0] is False
    assert not alvo.exists()


def test_delegacao_fecha_so_quando_o_problema_passou():
    from gateway import atlas, prometeu
    fracos = [{"model": "ainda-fraco:7b"}]
    for alvo in ("voltou:7b", "ainda-fraco:7b", "nvidia/x/y"):
        atlas.criar_delegacao(alvo=f"prometeu:{alvo}", titulo=f"Modelo {alvo} abaixo de 50% (40% em 7 dias)",
                              acao_pedida="ver", origem="prometeu")
    for slo in ("modelos_fracos", "timeouts_titular"):
        atlas.criar_delegacao(alvo=f"prometeu:socrates:prometeu:{slo}", titulo=slo, acao_pedida="ver", origem="prometeu")
    saude = {"fracos": fracos, "modelos_fracos": 1, "modelos_quarentena": 0,
             "candidatos_guardiao": [{"model": "bom:7b", "taxa_ok_pct": 98.0, "timeouts_24h": 0}]}
    fechadas = prometeu.fechar_delegacoes_resolvidas(saude)
    assert {"voltou:7b", "socrates:prometeu:timeouts_titular"} <= set(fechadas)
    assert not {"ainda-fraco:7b", "nvidia/x/y", "socrates:prometeu:modelos_fracos"} & set(fechadas)


def test_download_barrado_nao_impede_a_arena(monkeypatch):
    from gateway import prometeu
    provados = []
    args = dict(instalados_override=["phi4:14b"], baixando_override=[], avaliar_fn=provados.append,
                instalar_fn=lambda mod, **k: {"ok": False, "status": "bloqueado_resultado"})
    assert prometeu.garantir_arsenal_autonomo(**args)["status"] == "avaliando_arena" and provados == ["phi4:14b"]
    monkeypatch.setattr(arena, "_em_prova", {"phi4:14b"})
    assert prometeu.garantir_arsenal_autonomo(**args)["status"] == "arena_em_andamento" and len(provados) == 1


def test_matriz_mostra_a_nota_do_modelo_entregue(monkeypatch):
    from gateway import prometeu
    linhas = [{"model": "qwen2.5-coder:7b", "funcao": "triagem_json", "nota_pct": 66.7}]
    monkeypatch.setattr(arena, "provas_validas", lambda: linhas)
    monkeypatch.setattr(arena, "melhor_modelo_para_funcao", lambda *a, **k: {
        "model": "phi4:14b", "nota_pct": 100.0, "fonte": "provas_codigo", "qualidade": "boa", "latencia_s": 1})
    f = prometeu.arma_para_agente("cerbero", instalados=["qwen2.5-coder:7b", "phi4:14b"])
    assert (f["modelo"], f["nota_arena_pct"], f["qualidade_arena"]) == ("qwen2.5-coder:7b", 66.7, "aceitavel")


def test_metrica_de_erro_24h_esquece_erro_velho():
    from gateway import panteao
    from gateway.maturidade_agentes import base
    for i, idade in enumerate((3600, 3 * 86400)):
        a = panteao.registrar_acao(agente="prometeu", tipo=f"teste_{i}", alvo=f"x{i}", severidade="baixa", detalhe="d",
                                   acao_tomada="a", status="erro")
        db.execute("UPDATE panteao_acoes SET criado_em=? WHERE acao_id=?", (time.time() - idade, a["acao_id"]))
    antes = db.one("SELECT COUNT(*) AS n FROM panteao_acoes WHERE agente='prometeu' AND status='erro' AND criado_em>=?",
                   (time.time() - 86400,))["n"]
    assert base.coletar_contexto_global(snap_jobs=[], snap_demeter={})["pa_por_ag"]["prometeu"]["erro"] == antes
