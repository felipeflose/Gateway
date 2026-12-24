import json

from gateway import ariadne


def test_fio_mostra_fila_antes_do_historico(tmp_path, monkeypatch):
    (tmp_path / "fila").mkdir()
    (tmp_path / "fila" / "a.json").write_text(json.dumps({"ramo": "sdlc:claude/x", "quando": 5}))
    (tmp_path / "historico.jsonl").write_text(
        json.dumps({"ramo": "esteira/KAN-1", "status": "promovido", "quando": 1}) + "\nquebrado\n"
        + json.dumps({"ramo": "claude/y", "status": "revertido", "quando": 2, "motivo": "m"}) + "\n")
    monkeypatch.setattr(ariadne.jano, "_pasta", lambda: tmp_path)
    q = ariadne.quadro()
    assert [(p["quem"], p["estado"]) for p in q["pedidos"]] == [
        ("claude", "na fila"), ("claude", "revertido"), ("esteira", "promovido")]
    assert [a["nome"] for a in q["agentes"]] == ["Ariadne", "Angelia"]


def test_painel_desenha_ariadne_na_aba_do_jano():
    from pathlib import Path
    html = (Path(__file__).resolve().parents[1] / "gateway" / "panel.html").read_text(encoding="utf-8")
    assert "await quadroAriadne(v)" in html and "async function quadroAriadne" in html


def _falha(tmp_path, monkeypatch, aprova=True):
    import time
    (tmp_path / "fila").mkdir()
    (tmp_path / "historico.jsonl").write_text(json.dumps(
        {"ramo": "claude/z", "status": "revertido", "quando": time.time(),
         "motivo": "falhou em /Users/fulano/x token=abc123 a@b.com"}) + "\n")
    monkeypatch.setattr(ariadne.jano, "_pasta", lambda: tmp_path)
    guardado, pedidos = {}, []
    monkeypatch.setattr(ariadne.db, "kv_get", lambda k, d=None: guardado.get(k, d))
    monkeypatch.setattr(ariadne.db, "kv_set", guardado.__setitem__)
    monkeypatch.setattr(ariadne.audit, "record", lambda *a, **k: None)
    monkeypatch.setattr(ariadne.zeus_ordem, "perguntar", lambda a, p: {"aprova": aprova, "porque": "não"})
    monkeypatch.setattr(ariadne.cura, "sem_cota_ate", lambda: None)
    monkeypatch.setattr(ariadne.cura, "chamar_agy",
                        lambda texto, s, **k: pedidos.append(texto) or {"dono": "claude", "passo": "refaça"})
    return pedidos


def test_entrega_que_falhou_recebe_orientacao_uma_vez_e_sem_dado_pessoal(tmp_path, monkeypatch):
    pedidos = _falha(tmp_path, monkeypatch)
    assert ariadne.orientar_pendente().startswith("claude/z@")
    assert ariadne.orientar_pendente() == ""
    assert len(pedidos) == 1 and not any(x in pedidos[0] for x in ("fulano", "abc123", "a@b.com"))
    assert ariadne.quadro()["pedidos"][0]["orientacao"]["passo"] == "refaça"


def test_sem_autorizacao_do_zeus_o_agy_nao_e_chamado(tmp_path, monkeypatch):
    pedidos = _falha(tmp_path, monkeypatch, aprova=False)
    ariadne.orientar_pendente()
    assert pedidos == [] and "Zeus" in ariadne.quadro()["pedidos"][0]["orientacao"]["erro"]


def test_o_desenho_do_rio_recebe_o_fio_e_a_tabela_sai_do_topo(tmp_path, monkeypatch):
    (tmp_path / "fila").mkdir()
    (tmp_path / "fila" / "a.json").write_text('{"ramo": "claude/a", "quando": 2}')
    (tmp_path / "historico.jsonl").write_text('{"ramo": "claude/b", "status": "promovido", "quando": 1}\n')
    monkeypatch.setattr(ariadne.jano, "_pasta", lambda: tmp_path)
    assert ariadne.resumo() == {"fila": 1, "ultima": {"estado": "promovido", "quando": 1}}
    from pathlib import Path
    html = (Path(ariadne.__file__).parent / "panel.html").read_text(encoding="utf-8")
    assert '<details class="card" style="margin-bottom:12px"><summary>🧵' in html


def test_sem_cota_no_agy_a_angelia_assume(tmp_path, monkeypatch):
    pedidos = _falha(tmp_path, monkeypatch)
    monkeypatch.setattr(ariadne.cura, "sem_cota_ate", lambda: 9e12)
    monkeypatch.setattr(ariadne, "_angelia", lambda texto: {"dono": "jano", "passo": "tente de novo"})
    ariadne.orientar_pendente()
    o = ariadne.quadro()["pedidos"][0]["orientacao"]
    assert pedidos == [] and (o["quem"], o["passo"], o["erro"]) == ("angelia", "tente de novo", "")


def test_angelia_entra_na_pista_do_claude():
    from gateway import claude_fila
    assert "angelia" in claude_fila.QUEM


def test_pedido_de_qualquer_agente_aparece_no_fio(monkeypatch):
    from gateway import atlas
    atlas.criar_delegacao(alvo="investigador", titulo="Perseu quer uma síntese", acao_pedida="sintetizar",
                          origem="semideus")
    achado = [p for p in ariadne.quadro()["dos_agentes"] if p["pedido"] == "Perseu quer uma síntese"]
    assert [(p["quem"], p["para"], p["estado"]) for p in achado] == [("semideus", "investigador", "pendente")]


def test_ariadne_da_dono_e_prazo_e_devolve_a_resposta():
    from gateway import atlas
    did = atlas.criar_delegacao(alvo="alvo-conducao", titulo="Cérbero pede ajuda", acao_pedida="ver",
                                origem="cerbero", prioridade="alta")["delegacao_id"]
    r = ariadne.resposta(did)
    assert (r["dono"], r["prazo"] - r["quando"], r["vencido"], r["estado"]) == ("Hades", 4 * 3600, False, "pendente")
    atlas.atualizar_delegacao(did, "concluida", "feito")
    assert (ariadne.resposta(did)["estado"], ariadne.resposta(did)["resposta"]) == ("concluida", "feito")
    assert did in [p["id"] for p in ariadne.dos_agentes(500)]


def test_prazo_vencido_e_pedido_sem_n2():
    assert ariadne.conduzir("ninguem", "critica", 0.0, agora=7200.0) == {"dono": "Felipe", "prazo": 3600.0, "vencido": True}
    assert ariadne.resposta("nao-existe") is None
