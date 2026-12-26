import json

from gateway import jano, limentino, viagem


def _fila(tmp_path, monkeypatch, pedidos, leva):
    monkeypatch.setattr(jano, "PROD", tmp_path)             # NUNCA a fila de verdade: processar() apaga o que entrega
    fila = tmp_path / "data" / "jano" / "fila"
    fila.mkdir(parents=True)
    assert jano._pasta() == fila.parent
    for nome, p in pedidos.items():
        (fila / f"{nome}.json").write_text(json.dumps(p))
    monkeypatch.setattr(limentino, "_ler", lambda amb: {"agenda": leva} if leva else {})
    entregues = []
    monkeypatch.setattr(jano, "entregar", lambda ramo, **k: entregues.append(ramo) or {"status": "promovido"})
    monkeypatch.setattr(jano, "_avisar_card", lambda *a: None)
    jano.processar()
    return sorted(entregues), sorted(a.stem for a in fila.glob("*.json"))


PEDIDOS = {"cedo": {"ramo": "esteira/KAN-1", "card": "KAN-1", "quando": 100},
           "tarde": {"ramo": "esteira/KAN-2", "card": "KAN-2", "quando": 300},
           "semcard": {"ramo": "claude/x", "card": "", "quando": 300}}


def test_so_vai_o_card_que_embarcou_na_leva(tmp_path, monkeypatch):
    assert _fila(tmp_path, monkeypatch, PEDIDOS, 200) == (["claude/x", "esteira/KAN-1"], ["tarde"])


def test_sem_agenda_nada_fica_preso(tmp_path, monkeypatch):
    assert _fila(tmp_path, monkeypatch, PEDIDOS, 0)[1] == []


def test_a_marca_do_qa_e_a_hora_da_leva(monkeypatch):
    monkeypatch.setattr(limentino, "_ler", lambda amb: {"agenda": 200})
    assert jano.embarcou(PEDIDOS["cedo"]) and not jano.embarcou(PEDIDOS["tarde"])
    assert viagem.marca_de_chegada({"KAN-1": "trinacia", "KAN-9": "circe"}, {"KAN-1": 50, "KAN-9": 60},
                                   {"KAN-1"}, 200) == {"KAN-1": 200, "KAN-9": 60}


def test_a_agenda_e_conferida_entre_uma_entrega_e_outra(monkeypatch, tmp_path):
    from gateway import limentino
    monkeypatch.setattr(jano, "PROD", tmp_path)
    fila = jano._pasta() / "fila"
    fila.mkdir(parents=True, exist_ok=True)
    assert tmp_path in fila.parents
    for n in ("a", "b"):
        (fila / f"{n}.json").write_text('{"ramo": "%s", "card": ""}' % n, encoding="utf-8")
    passos = []
    monkeypatch.setattr(limentino, "agendar", lambda *a: passos.append("agenda"))
    monkeypatch.setattr(jano, "entregar", lambda ramo, **k: passos.append(ramo) or {"status": "promovido"})
    assert jano.processar() == 2 and passos.count("agenda") == 2 and passos[0] == "agenda"
