"""A prova de código cobra os erros que a esteira comete, e quem acerta na esteira é chamado primeiro (30/12/2026)."""
import json
import time

from gateway import arena_prometeu, arena_provas, db, tartaro


def _avaliar(nome, resposta):
    t = next(t for t in arena_provas.TAREFAS_FUNCAO["codigo_patch"] if t["id"] == nome)
    return t["avaliar"](json.dumps(resposta))[0]


def test_resposta_certa_passa_e_o_erro_real_reprova():
    certo = "import time\nfrom unittest.mock import patch\ndef testar_relogio():\n    with patch('time.time', return_value=100.0):\n        assert time.time() == 100.0\n    return True"
    assert _avaliar("real_importa_o_que_usa", {"codigo": certo})
    assert not _avaliar("real_importa_o_que_usa", {"codigo": certo.replace("from unittest.mock import patch\n", "")})
    sem_raise = "def avaliar_compactacao(a, b, c, d):\n    return b >= a and d < c"
    assert not _avaliar("real_levanta_valueerror", {"codigo": sem_raise})
    assert _avaliar("real_trocar_trecho", {"antigo": "round(erro / total * 100, 0)", "novo": "round(erro / total * 100, 1)"})
    assert not _avaliar("real_trocar_trecho", {"antigo": "if total == 0:", "novo": "if total == 0:"})      # aparece 2x
    assert not _avaliar("real_trocar_trecho", {"antigo": "return erro", "novo": "x"})                      # não existe


def test_contar_por_hora():
    certo = ("def por_hora(linhas, agora):\n    fim = int(agora // 3600) * 3600\n"
             "    b = {fim - i * 3600: {'hora': fim - i * 3600, 'llm': 0, 'erros': 0} for i in range(23, -1, -1)}\n"
             "    for r in linhas:\n        h = int(r['created_at'] // 3600) * 3600\n"
             "        if h in b and r['status'] in ('completed', 'failed'):\n"
             "            b[h]['llm'] += 1\n            b[h]['erros'] += r['status'] == 'failed'\n    return list(b.values())")
    assert _avaliar("real_contar_por_hora", {"codigo": certo})


def test_acerto_na_esteira_exige_amostra():
    agora = time.time()
    db.execute("CREATE TABLE IF NOT EXISTS sdlc_historico (tipo TEXT, chave TEXT, quando DOUBLE PRECISION, dados TEXT)")
    for i, (m, ok) in enumerate([("a:7b", True)] * 3 + [("a:7b", False)] * 3 + [("b:7b", True)] * 2):
        db.execute("INSERT INTO sdlc_historico(tipo, chave, quando, dados) VALUES('tentativa', ?, ?, ?)",
                   (f"K-{i}", agora, json.dumps({"modelo": m, "ok": ok})))
    assert arena_prometeu.acerto_na_esteira() == {"a:7b": 0.5}


def test_erro_de_card_nao_conta_contra_o_modelo():
    for erro in ("Aceite já passa antes do código", "ERROR: not found: tests/t.py::test_x", "nenhum modelo da esteira"):
        assert tartaro._NAO_E_DO_MODELO.search(erro), erro
    assert not tartaro._NAO_E_DO_MODELO.search("NameError: name 'patch' is not defined")


def test_quem_acerta_na_esteira_vem_antes_de_quem_so_tem_nota(monkeypatch):
    monkeypatch.setattr(arena_prometeu, "_placar_unificado", lambda *a, **k: [
        {"model": m, "size_gb": 8.4, "instalado": True, "aptidao": "liberado",
         "funcoes": {"codigo_patch": {"nota_pct": nota, "latencia_s": 5}}} for m, nota in (("prova:14b", 100), ("obra:14b", 70))])
    assert arena_prometeu.armas_por_nivel("senior")[0] == "prova:14b"
    monkeypatch.setattr(arena_prometeu, "acerto_na_esteira", lambda *a: {"prova:14b": 0.07, "obra:14b": 0.32})
    assert arena_prometeu.armas_por_nivel("senior") == ["obra:14b", "prova:14b"]


def test_nota_de_prova_nao_passa_na_frente_de_quem_ja_entrega(monkeypatch):
    """Sem tentativa real, nota 100 não vale 100% de acerto: o cogito passava na frente do 14b que entrega (30/12/2026)."""
    monkeypatch.setattr(arena_prometeu, "_placar_unificado", lambda *a, **k: [
        {"model": m, "size_gb": 8.4, "instalado": True, "aptidao": "liberado",
         "funcoes": {"codigo_patch": {"nota_pct": nota, "latencia_s": 5}}}
        for m, nota in (("nunca-tentado:14b", 100), ("entrega:14b", 70), ("erra:14b", 100))])
    monkeypatch.setattr(arena_prometeu, "acerto_na_esteira", lambda *a: {"entrega:14b": 0.33, "erra:14b": 0.07})
    assert arena_prometeu.armas_por_nivel("senior") == ["entrega:14b", "nunca-tentado:14b"]


def test_pleno_usa_o_14b_que_ja_entrega(monkeypatch):
    """Card pleno morria no modelo sem histórico e nunca chegava ao que entrega (Felipe aprovou, 30/12/2026)."""
    monkeypatch.setattr(arena_prometeu, "_placar_unificado", lambda *a, **k: [
        {"model": m, "size_gb": gb, "instalado": True, "aptidao": "liberado",
         "funcoes": {"codigo_patch": {"nota_pct": 100, "latencia_s": 5}}}
        for m, gb in (("novo:7b", 5.0), ("entrega:14b", 8.4))])
    monkeypatch.setattr(arena_prometeu, "acerto_na_esteira", lambda *a: {"entrega:14b": 0.33})
    assert arena_prometeu.armas_por_nivel("pleno") == ["entrega:14b", "novo:7b"]
    assert arena_prometeu.armas_por_nivel("junior") == []                       # o júnior segue leve
    monkeypatch.setattr(arena_prometeu, "acerto_na_esteira", lambda *a: {"entrega:14b": 0.07})
    assert arena_prometeu.armas_por_nivel("pleno") == ["novo:7b"]              # quem não entrega não sobe de faixa


def test_toda_prova_de_codigo_mede_uma_habilidade_e_cada_habilidade_tem_ao_menos_3():
    ids = [t["id"] for t in arena_provas.TAREFAS_FUNCAO["codigo_patch"]]
    marcadas = [i for lista in arena_provas.HABILIDADES.values() for i in lista]
    assert sorted(ids) == sorted(marcadas) and all(len(x) >= 3 for x in arena_provas.HABILIDADES.values())


def test_placar_diz_em_que_o_modelo_e_bom():
    det = [{"id": t["id"], "ok": t["id"] in arena_provas.HABILIDADES["trocar_trecho"]}
           for t in arena_provas.TAREFAS_FUNCAO["codigo_patch"]]
    db.garantir_modelo("troca:7b")
    db.execute("INSERT INTO prometeu_provas(model, funcao, nota_pct, detalhes, medido_em) "
               "VALUES('troca:7b','codigo_patch',20,?,1)", (json.dumps(det),))
    p = arena_prometeu.placar_habilidades()["troca:7b"]
    assert (p["trocar_trecho"]["acertos"], p["trocar_trecho"]["total"]) == (3, 3)
    assert (p["funcao_nova"]["acertos"], p["funcao_nova"]["total"]) == (0, 5)


def test_painel_recebe_as_modalidades_com_todos_os_itens():
    h = arena_prometeu.resumo_arena()["habilidades"]
    ids = [i["id"] for m in h["modalidades"] for i in m["itens"]]
    assert sorted(ids) == sorted(t["id"] for ts in arena_provas.TAREFAS_FUNCAO.values() for t in ts)
    nomes = " ".join(m["nome"] for m in h["modalidades"])
    assert all(n in nomes for n in ("Triagem", "Código", "Spec", "SQL", "Segurança", "Juiz de KPI"))
    assert all(i["pede"] != i["id"] for m in h["modalidades"] for i in m["itens"])   # descrição que se lê
