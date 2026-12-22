import json
import time

import pytest

from gateway import db, jira, odisseu, odisseu_fatias

MOLDE = ("O QUE: soma\nASSINATURA: soma(a, b)\nEXEMPLOS: soma(1, 2)==3\nCASOS-LIMITE: zero\nPASSOS: ajustar\n"
         "NÃO FAÇA: quebrar\n")


def _desc(arquivos):
    return f"Pedido: x\nSpec: card\nNível: 1\nArquivos: {arquivos}\nAceite: python3 -c 'import a'\n{MOLDE}"


def _issue(key, desc, labels):
    return {"key": key, "fields": {"summary": f"Card {key}", "labels": labels, "description": desc,
                                   "parent": {"key": "KAN-99"}}}


@pytest.fixture
def app(tmp_path):
    for a in ("a.py", "b.py", "c.py"):
        (tmp_path / a).write_text("X = 1\n")
    db.execute("INSERT INTO apps(name, manifest, status, created_at, updated_at) VALUES(?, ?, 'active', 0, 0)",
               ("demo", json.dumps({"sdlc": {"pasta": str(tmp_path)}, "jira_epic": "KAN-99"})))
    return "demo"


class Jira:
    def __init__(self, issues=(), quebra_em=None):
        self.issues, self.criados, self.comentarios, self.labels, self.quebra_em = list(issues), [], [], [], quebra_em

    def buscar(self, jql):
        return self.issues if jql == odisseu.JQL_ENTRADA else []

    def criar(self, epico, titulo, descricao, labels):
        if self.quebra_em == len(self.criados):
            raise RuntimeError("Jira caiu")
        self.criados.append({"epico": epico, "titulo": titulo, "descricao": descricao, "labels": labels})
        return f"KAN-{500 + len(self.criados)}"

    def atualizar_card(self, key, descricao, add_labels=()):
        self.labels += list(add_labels)

    def comentar(self, key, texto):
        self.comentarios.append(texto)


def _pedir(vistos, entregas=(), planos=None, desc=None):
    def pedir(prompt, titulo, **k):
        if titulo.startswith("planejar"):
            (planos if planos is not None else []).append(prompt)
            return {"ok": True, "response": json.dumps({"entregas": list(entregas)})}
        vistos.append(prompt)
        return {"ok": True, "model": "m", "response": json.dumps(
            {"conseguiu": True, "resumo": "ok", "descricao_nova": desc or _desc("a.py")})}
    return pedir


def test_porta_so_deixa_a_label_no_card_pronto(app):
    labels = ["demo", "sdlc", "pronto-para-ia"]
    assert odisseu_fatias.labels_na_porta(app, "t", _desc("a.py"), labels) == labels
    assert odisseu_fatias.labels_na_porta(app, "t", _desc("a.py, b.py"), labels) == ["demo", "sdlc"]
    assert odisseu_fatias.labels_na_porta(app, "t", "faz aí", ["demo", "sdlc/demo/pronto-para-ia"]) == ["demo"]


def test_card_que_vem_das_apps_passa_pela_porta(app, monkeypatch):
    enviados = []
    monkeypatch.setattr(jira, "via", lambda: "token")
    monkeypatch.setattr(jira, "_via_token", lambda projeto, cards: (enviados.extend(cards) or ["KAN-1"] * len(cards), {}))
    a = {"name": app, "manifest": {"jira": {"project": "KAN", "create_epics": True}}}
    card = {"tipo": "Tarefa", "summary": "s", "labels": ["sdlc", "pronto-para-ia"]}
    jira.criar(a, [{**card, "description": "vago"}, {**card, "description": _desc("a.py")}])
    assert ["pronto-para-ia" in c["labels"] for c in enviados] == [False, True]


def test_pedido_grande_vira_varios_cards_em_ordem(app):
    j, vistos = Jira(), []
    entregas = [{"titulo": "Soma", "pedido": "somar dois números", "arquivo": "a.py"},
                {"titulo": "Rota da soma", "pedido": "expor a soma na rota", "arquivo": "b.py"}]
    r = odisseu.processar_card(_issue("KAN-10", _desc("a.py, b.py, c.py"), ["demo"]), jira=j,
                               pedir=_pedir(vistos, entregas), falha={"motivo": "reprovado"})
    assert r["status"] == "ajustado" and "fatiado" in j.labels
    assert "ESTE CARD ENTREGA SÓ ISTO: Soma. somar dois números" in vistos[0]
    # b.py veio do modelo; c.py o modelo esqueceu e o código recuperou
    assert [c["titulo"] for c in j.criados] == ["[demo] Rota da soma", "[demo] Parte que mexe em c.py"]
    assert "Depende de: KAN-10" in j.criados[0]["descricao"] and "Depende de: KAN-501" in j.criados[1]["descricao"]
    assert all(c["epico"] == "KAN-99" and "pronto-para-ia" not in c["labels"] for c in j.criados)


def test_card_pequeno_fatia_e_fatiado_nao_geram_cards(app):
    j = Jira()
    odisseu.processar_card(_issue("KAN-10", "Pedido: soma\nArquivos: a.py", ["demo"]), jira=j, pedir=_pedir([]))
    entregas = [{"titulo": t, "pedido": "y", "arquivo": "b.py"} for t in ("x", "z")]
    for label in ("fatia", "fatiado"):
        odisseu.processar_card(_issue("KAN-11", _desc("a.py, b.py"), ["demo", label]), jira=j,
                               pedir=_pedir([], entregas))
    assert j.criados == []


def test_limite_de_fatias_e_queda_do_jira_deixam_o_resto_escrito(app):
    fatias = [{"titulo": f"F{i}", "pedido": f"p{i}", "arquivo": ""} for i in range(2, 9)]
    args = dict(key="KAN-10", app=app, epico="KAN-99", titulo="t", desc_original="d", fatias=fatias)
    j = Jira()
    assert len(odisseu_fatias.criar(j, **args)) == 4
    assert "F6: p6" in j.comentarios[0] and "F8: p8" in j.comentarios[0] and "F5" not in j.comentarios[0]
    j = Jira(quebra_em=1)
    assert len(odisseu_fatias.criar(j, **args)) == 1
    assert all(f"F{i}: p{i}" in j.comentarios[0] for i in range(3, 9))


def test_fatia_espera_a_anterior_fechar(app):
    fatia = _issue("KAN-501", "Pedido: y\nDepende de: KAN-10", ["demo", "sdlc", "fatia"])
    pai = _issue("KAN-10", _desc("a.py"), ["demo", "sdlc", "pronto-para-ia"])
    r = odisseu.rodar_ciclo(jira=Jira([pai, fatia]), pedir=_pedir([]))
    assert [x["key"] for x in r["resultados"]] == ["KAN-10"]
    r = odisseu.rodar_ciclo(jira=Jira([fatia]), pedir=_pedir([]))
    assert [x["key"] for x in r["resultados"]] == ["KAN-501"]


def test_reprovado_pela_esteira_volta_com_o_motivo_ate_o_limite(app):
    card = _issue("KAN-10", _desc("a.py"), ["demo", "sdlc"])
    vistos, planos = [], []
    for volta in range(1, 5):
        db.kv_set("sdlc_execucoes", [{"key": "KAN-10", "status": "falhou", "fim": time.time() + 60,
                                      "motivo": "Nenhuma alteração para commitar (diff vazio)"}])
        if volta == 1:
            odisseu._salvar_card(card_key="KAN-10", app=app, titulo="t", nota_antes=0, nota_depois=100, problemas=[],
                                 status="ajustado", resumo_acao="ok")
        odisseu.rodar_ciclo(jira=Jira([card]), pedir=_pedir(vistos, planos=planos))
    assert "A TENTATIVA ANTERIOR FALHOU" in planos[0]
    assert len(vistos) == 2 and "Aceite já passava sem mudança" in vistos[0]   # 3 tentativas contando a primeira


def test_falha_antiga_ou_de_infra_nao_reabre(app):
    card = _issue("KAN-10", _desc("a.py"), ["demo", "sdlc"])
    row = {"status": "ajustado", "tentativas": 1, "atualizado_em": 100}
    assert odisseu._devolvido_pela_esteira(card, row, {"fim": 200}) is True
    assert odisseu._devolvido_pela_esteira(card, row, {"fim": 50}) is False
    db.kv_set("sdlc_execucoes", [{"key": "KAN-10", "status": "infra_adiada", "fim": 200}])
    assert odisseu_fatias.falhas_da_esteira() == {}


def test_card_da_iris_reprovado_tambem_recebe_o_motivo(app, monkeypatch):
    monkeypatch.setattr(odisseu.zeus, "confirmar_prioridade_iris", lambda issue, app=None: {
        "rebaixada": False, "aprovada": True, "motivo": "ok", "comentario_zeus": ""})
    card = _issue("KAN-10", _desc("a.py"), ["demo", "sdlc", "iris/prioridade-total"])
    odisseu.rodar_ciclo(jira=Jira([card]), pedir=_pedir([]))          # 1ª vez: assume o card
    db.kv_set("sdlc_execucoes", [{"key": "KAN-10", "status": "falhou", "fim": time.time() + 60, "motivo": "1 skipped"}])
    vistos = []
    odisseu.rodar_ciclo(jira=Jira([card]), pedir=_pedir(vistos))
    assert len(vistos) == 1 and "Nenhum teste rodou" in vistos[0]


def test_plano_fora_do_formato_nao_fatia():
    for ruim in (None, [], "x", {"entregas": "x"}, {"entregas": [1, {"titulo": "só título"}]}):
        assert odisseu_fatias.ler_plano(ruim) == []
    so_teste = {"titulo": "Escrever testes", "pedido": "testar", "arquivo": "tests/test_a.py"}
    assert odisseu_fatias.ler_plano({"entregas": [so_teste]}) == []


def test_arquivo_grande_sem_trecho_real_nao_passa(app, tmp_path):
    linhas = [f"linha_{i} = {i}" for i in range(400)]
    linhas[200] = "def reenfileirar(): pass"
    (tmp_path / "a.py").write_text("\n".join(linhas) + "\n")
    aud = odisseu.auditar_card(_issue("KAN-1", _desc("a.py"), ["demo"]))
    assert aud["pronto"] is False and "arquivo novo e pequeno" in aud["problemas"][0]
    troca = "<<<<\n{}\n====\nx = 1\n>>>>\n"
    inventado = odisseu.auditar_card(_issue("KAN-1", _desc("a.py") + troca.format("def nada(): pass"), ["demo"]))
    assert inventado["pronto"] is False
    real = odisseu.auditar_card(_issue("KAN-1", _desc("a.py") + troca.format("def reenfileirar(): pass"), ["demo"]))
    assert real["pronto"] is True
    assert "def reenfileirar(): pass" in odisseu_fatias.trechos(tmp_path, ["a.py"], "reenfileirar delegação")
    assert odisseu_fatias.trechos(tmp_path, ["b.py"], "reenfileirar") == ""


def test_etapas_no_mesmo_arquivo_ficam_num_card_so():
    e = [{"titulo": t, "pedido": "p", "arquivo": a} for t, a in (("Mapear", "a.py"), ("Definir", "`a.py` (novo)"))]
    assert odisseu_fatias.ler_plano({"entregas": e}) == []
    e[1]["arquivo"] = "b.py"
    assert [x["arquivo"] for x in odisseu_fatias.ler_plano({"entregas": e})] == ["a.py", "b.py"]


def test_pergunta_nao_mostra_os_passos_ao_modelo():
    p = odisseu_fatias.prompt_plano("T", "O QUE: juros\n\nPASSOS: 1) mapear\n2) definir\n\nNÃO FAÇA: apagar", "a.py")
    assert "O QUE: juros" in p and "NÃO FAÇA: apagar" in p and "1) mapear" not in p and "2) definir" not in p


def test_so_o_card_reprovado_paga_a_pergunta_do_plano(app):
    planos = []
    card = _issue("KAN-10", _desc("a.py, b.py"), ["demo"])
    odisseu.processar_card(card, jira=Jira(), pedir=_pedir([], planos=planos))
    assert planos == []
    odisseu.processar_card(card, jira=Jira(), pedir=_pedir([], planos=planos), falha={"motivo": "reprovado"})
    assert len(planos) == 1
