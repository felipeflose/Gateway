"""A nota da Arena tem de medir o modelo, não a fila (22/12/2026)."""
import json
import re
import threading
import time
import uuid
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
    "real_importa_o_que_usa": {"codigo": "import time\nfrom unittest.mock import patch\ndef testar_relogio():\n"
                                          "    with patch('time.time', return_value=100.0):\n"
                                          "        assert time.time() == 100.0\n    return True"},
    "real_levanta_valueerror": {"codigo": "def avaliar_compactacao(a, b, c, d):\n"
                                           "    if not (0 <= a <= 1 and 0 <= b <= 1) or c <= 0 or d <= 0:\n"
                                           "        raise ValueError('fora')\n    return b >= a and d < c"},
    "real_contar_por_hora": {"codigo": "def por_hora(linhas, agora):\n    fim = int(agora // 3600) * 3600\n"
                                        "    b = {h: {'hora': h, 'llm': 0, 'erros': 0} for h in range(fim - 82800, fim + 1, 3600)}\n"
                                        "    for r in linhas:\n        h = int(r['created_at'] // 3600) * 3600\n"
                                        "        if h in b and r['status'] in ('completed', 'failed'):\n"
                                        "            b[h]['llm'] += 1\n            b[h]['erros'] += r['status'] == 'failed'\n"
                                        "    return list(b.values())"},
    "real_trocar_trecho": {"antigo": "round(erro / total * 100, 0)", "novo": "round(erro / total * 100, 1)"},
    'corrigir_media_movel': {'codigo': 'def media_movel(v, n):\n    return [sum(v[i:i+n]) / n for i in range(len(v) - n + 1)]'},
    'validar_prioridade': {'codigo': "def prioridade(t):\n    if t is None or t.strip() not in ('0','1','2','3','4','5'):\n        raise ValueError(t)\n    return int(t)"},
    'validar_card': {'codigo': "def faltando(c):\n    if not isinstance(c, dict):\n        raise TypeError\n    return [k for k in ('titulo','arquivos','aceite') if not (c.get(k).strip() if isinstance(c.get(k), str) else c.get(k))]"},
    'trocar_so_uma_das_iguais': {'antigo': '    if len(fila) >= 10:\n        return False\n    fila.insert(0, item)', 'novo': '    if len(fila) >= 12:\n        return False\n    fila.insert(0, item)'},
    'trocar_formula': {'antigo': '(1 - pct)', 'novo': '(1 - pct / 100)'},
    'acrescentar_media': {'codigo': 'def media_segundos(t):\n    return total_segundos(t) / len(t) if t else 0.0'},
    'acrescentar_falhas': {'codigo': 'def nomes_com_falha(t):\n    return [x.nome for x in sorted(t, key=lambda x: -x.segundos) if not x.ok]'},
    'acrescentar_metodo_json': {'codigo': 'import json\nfrom dataclasses import asdict\ndef para_json(t):\n    return json.dumps([asdict(x) for x in t])'},
    'teste_de_par': {'codigo': 'def testar():\n    assert eh_par(2) and not eh_par(3)'},
    'teste_de_limite': {'codigo': 'def testar():\n    assert cabe([0]*9) and not cabe([0]*10)'},
    'teste_de_excecao': {'codigo': "def testar():\n    assert raiz(9) == 3\n    try:\n        raiz(-1)\n    except ValueError:\n        return\n    raise AssertionError('sem erro')"},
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


def _tarefa(model, status, erro="", n=1):
    db.garantir_modelo(model)
    for _ in range(n):
        db.execute("INSERT INTO ai_tasks(task_id, app, category, model, status, error, created_at) VALUES(?,?,?,?,?,?,?)",
                   (uuid.uuid4().hex, None, "t", model, status, erro, time.time() - 60))


def test_socrates_nao_cobra_do_modelo_o_que_nao_e_culpa_dele():
    from gateway import socrates
    _tarefa("inocente:7b", "completed", n=6)
    _tarefa("inocente:7b", "cancelled", "cancelada", n=20)
    _tarefa("inocente:7b", "failed", "modelo 'x' não instalado e o download falhou: SSD com 6 GB livres", n=20)
    _tarefa("inocente:7b", "failed", "request (4509 tokens) exceeds the available context size", n=5)
    _tarefa("culpado:7b", "completed", n=4)
    _tarefa("culpado:7b", "failed", "timed out", n=6)
    cobrados = {k["kpi_id"] for k in socrates.coletar_kpis_modelos_arsenal(instalados_override=["inocente:7b"])}
    assert "prometeu:modelo_historico:inocente:7b" not in cobrados
    assert "prometeu:modelo_historico:culpado:7b" in cobrados


def test_socrates_nao_pergunta_de_modelo_que_o_garimpo_dispensou():
    from gateway import socrates
    for m, st in (("dispensado:1b", "apagado"), ("mantido:1b", "mantido")):
        db.garantir_modelo(m)
        db.execute("INSERT INTO garimpo(model, status) VALUES(?,?)", (m, st))
        db.execute("INSERT INTO model_cards(model, card, aptidao, versao_bateria, medido_em) VALUES(?, '{}', 'liberado', 1, 1)", (m,))
    cobrados = {k["kpi_id"] for k in socrates.coletar_kpis_modelos_arsenal(instalados_override=["phi4:14b"])}
    assert "prometeu:modelo_nao_arma:mantido:1b" in cobrados
    assert "prometeu:modelo_nao_arma:dispensado:1b" not in cobrados


def test_reinicio_nao_faz_a_prova_recomecar_do_zero():
    pedidas = []

    def chamar(model, prompt, funcao):
        pedidas.append(funcao)
        return '{"x": 1}', 1.0, None
    arena.avaliar_modelo("retoma:7b", funcoes=["triagem_json"], chamar_fn=chamar)
    pedidas.clear()
    arena.avaliar_modelo("retoma:7b", chamar_fn=chamar, so_faltam=True)
    assert "triagem_json" not in pedidas and set(pedidas) == set(arena.FUNCOES) - {"triagem_json"}
    assert arena.avaliar_modelo("retoma:7b", chamar_fn=chamar, so_faltam=True)["status"] == "ja_medido"


def test_garimpo_reabre_quem_nunca_foi_testado_por_culpa_do_mac():
    from gateway import garimpo
    casos = {"semdisco:1b": ("erro", "pull: volume externo (/Volumes/x) com 1.0 GB livres", None, "novo"),
             "teto:13b": ("erro", "pull: 'teto:13b' excede o teto de 12.0 GB", None, "erro"),
             "notavelha:1b": ("apagado", "não foi o melhor", "liberado", "novo"),
             "ruim:1b": ("apagado", "x", "barrado", "apagado")}
    for m, (st, mot, apt, _) in casos.items():
        db.garantir_modelo(m)
        db.execute("INSERT INTO garimpo(model, status, motivo, aptidao, tamanho_gb, prioridade) VALUES(?,?,?,?,1,1)", (m, st, mot, apt))
    garimpo.reabrir()
    for m, (*_, quer) in casos.items():
        assert db.one("SELECT status FROM garimpo WHERE model=?", (m,))["status"] == quer, m


def test_garimpo_nao_apaga_o_que_ja_estava_instalado_nem_decide_sem_prova(monkeypatch):
    from gateway import garimpo, model_cards, provas_codigo
    apagados = []

    class Fila:
        def installed_models(self):
            return [{"name": "minha:7b"}]

        def pull(self, m):
            return True, ""

        def delete_model(self, m):
            apagados.append(m)
            return True, ""
    monkeypatch.setattr(model_cards, "measure", lambda m, q: {"aptidao": "liberado", "tipo": "texto"})
    monkeypatch.setattr(provas_codigo, "medir", lambda m, q: {"notas": {"funcao": 0}})
    monkeypatch.setattr(arena, "avaliar_modelo", lambda m, **k: {"ok": True})
    assert garimpo.avaliar("minha:7b", Fila())["status"] == "mantido" and apagados == []
    monkeypatch.setattr(arena, "avaliar_modelo", lambda m, **k: {"ok": False, "status": "inconclusiva", "error": "fila ocupada"})
    with pytest.raises(model_cards.BatteryInterrupted):
        garimpo.avaliar("nova:7b", Fila())
    assert apagados == []


def test_resumo_da_arena_traz_toda_llm_com_situacao():
    for i in range(40):
        arena.avaliar_modelo(f"muitas-{i}:1b", funcoes=["triagem_json"], chamar_fn=lambda *a: ('{"x": 1}', 1.0, None))
    r = arena.resumo_arena(instalados=["muitas-0:1b"])
    por = {p["model"]: p for p in r["placar"]}
    assert len([m for m in por if m.startswith("muitas-")]) == 40
    assert por["muitas-0:1b"]["situacao"] == "espera" and por["muitas-0:1b"]["provas_feitas"] == 1
    assert {"cabem", "completas", "em_prova", "nunca_testadas", "segura_download"} <= set(r["testes"])


def test_garimpo_nao_guarda_para_sempre_o_que_ele_mesmo_baixou(monkeypatch):
    from gateway import garimpo, model_cards, provas_codigo
    discos, apagados = set(), []

    class Fila:
        def installed_models(self):
            return [{"name": m} for m in discos]

        def pull(self, m):
            discos.add(m)
            return True, ""

        def delete_model(self, m):
            apagados.append(m)
            return True, ""
    monkeypatch.setattr(garimpo, "_proximo", lambda q=None: "adiantada:1b")
    monkeypatch.setattr(garimpo, "vale_manter", lambda m: None)
    monkeypatch.setattr(model_cards, "measure", lambda m, q: {"aptidao": "liberado", "tipo": "texto"})
    monkeypatch.setattr(provas_codigo, "medir", lambda m, q: {"notas": {"funcao": 0}})
    monkeypatch.setattr(arena, "avaliar_modelo", lambda m, **k: {"ok": True})
    db.garantir_modelo("adiantada:1b")
    db.execute("DELETE FROM garimpo WHERE status IN ('baixado','baixando')")
    db.execute("INSERT INTO garimpo(model, status) VALUES('adiantada:1b', 'novo')")
    q = Fila()
    assert garimpo._baixar_adiantado(q) == "adiantada:1b"
    assert garimpo.avaliar("adiantada:1b", q)["status"] == "apagado" and apagados == ["adiantada:1b"]


def test_garimpo_sem_disco_devolve_o_modelo_para_a_fila():
    from gateway import disco, garimpo, model_cards

    class Fila:
        def __init__(self, why):
            self.why = why

        def installed_models(self):
            return []

        def pull(self, m):
            return False, self.why
    db.garantir_modelo("espera:1b")
    db.execute("INSERT INTO garimpo(model, status) VALUES('espera:1b', 'novo')")
    with pytest.raises(model_cards.BatteryInterrupted):
        garimpo.avaliar("espera:1b", Fila("faxina do SSD não conseguiu liberar espaço suficiente: caches"))
    assert db.one("SELECT status FROM garimpo WHERE model='espera:1b'")["status"] != "erro"
    assert garimpo.avaliar("espera:1b", Fila("excede o teto de 12.0 GB"))["status"] == "erro"
    # a régua do garimpo nunca é mais frouxa que a do pull
    assert garimpo.precisa_gb(4.7) >= disco.estimar_gb("x:7b") + disco.RESERVA_GB + 0.5
    assert disco.estimar_gb("smollm:135m") < 1


def test_prova_cortada_continua_protegida_e_e_a_primeira_a_voltar():
    from gateway import prometeu
    arena.avaliar_modelo("cortada:7b", chamar_fn=lambda *a: ("", 0.0, "Gateway reiniciado: tarefa interrompida"))
    assert arena.provando_agora() == set() and arena.em_prova() == {"cortada:7b"}      # sobrevive ao reinício
    provados = []
    prometeu.garantir_arsenal_autonomo(
        instalados_override=["outra:7b", "cortada:7b"], baixando_override=[], fila_livre_override=True,
        avaliar_fn=provados.append, instalar_fn=lambda m, **k: {"ok": False, "status": "bloqueado_resultado"})
    assert provados == ["cortada:7b"]
    arena.avaliar_modelo("cortada:7b", chamar_fn=lambda *a: ('{"x": 1}', 1.0, None))
    assert arena.em_prova() == set()                                                   # terminou: perde a proteção
